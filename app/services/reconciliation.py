"""Conciliación de cobros de la pasarela con las facturas del grupo."""

import csv
import io
from decimal import Decimal

# ------------------------------------------------------------
# CONSTANTS
# ------------------------------------------------------------
STATUS_PAID = "Pagada"
STATUS_PARTIAL = "Pago parcial"
STATUS_PENDING = "Pendiente"
STATUS_OVERPAID = "Pago en exceso"
STATUS_OBSERVED = "Observada"

PAYMENT_APPROVED = "aprobado"
PAYMENT_REFUND = "reembolso"
PAYMENT_REJECTED = "rechazado"

RESULT_COLUMNS = (
    "tipo", "documento", "empresa", "cliente", "moneda", "monto",
    "cobrado", "comision", "saldo_pendiente", "estado", "detalle",
)


# ------------------------------------------------------------
# BUSINESS METHODS
# ------------------------------------------------------------
def reconcile(invoices, payments):
    """Cruza pagos con facturas y devuelve estados, pagos sin factura, totales y observaciones."""
    invoice_map = {i["number"]: _new_invoice_result(i) for i in invoices}
    unique_payments, notes = _deduplicate(payments)
    unmatched = []
    for payment in unique_payments:
        invoice = invoice_map.get(payment["reference"])
        if invoice is None:
            unmatched.append(payment)
            continue
        _apply_payment(invoice, payment)
    results = [_resolve_status(r) for r in invoice_map.values()]
    return {
        "invoices": results,
        "unmatched_payments": unmatched,
        "totals": _currency_totals(results, unmatched),
        "notes": notes,
    }


def deduplicate_notes(payments):
    """Devuelve las observaciones de transacciones repetidas en una lista de pagos."""
    return _deduplicate(payments)[1]


def build_result_csv(result):
    """Genera el texto de resultado.csv con facturas, pagos sin factura y totales por moneda."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(RESULT_COLUMNS)
    for r in result["invoices"]:
        writer.writerow([
            "FACTURA", r["number"], r["company"], r["customer"], r["currency"], _fmt(r["amount"]),
            _fmt(r["collected"]), _fmt(r["fees"]), _fmt(r["balance"]), r["status"], " | ".join(r["details"]),
        ])
    for p in result["unmatched_payments"]:
        writer.writerow([
            "PAGO_SIN_FACTURA", p["transaction_id"], "", "", p["currency"], _fmt(p["amount"]),
            "", _fmt(p["fee"]), "", p["status"], "Referencia %s no existe en facturas" % p["reference"],
        ])
    for t in result["totals"]:
        writer.writerow([
            "TOTAL", t["currency"], "", "", t["currency"], _fmt(t["invoiced"]),
            _fmt(t["collected"]), _fmt(t["fees"]), _fmt(t["pending"]), "",
            "Pagos aprobados sin factura: %s" % _fmt(t["not_applied"]),
        ])
    for note in result["notes"]:
        writer.writerow(["OBSERVACION", "", "", "", "", "", "", "", "", "", note])
    return buffer.getvalue()


# ------------------------------------------------------------
# PRIVATE HELPERS
# ------------------------------------------------------------
def _fmt(value):
    """Da formato de dos decimales a un monto."""
    return "%.2f" % value


def _new_invoice_result(invoice):
    """Crea el acumulador de resultados de una factura."""
    return dict(invoice, collected=Decimal("0"), fees=Decimal("0"), observations=[],
                details=[], transactions=[], refunded=False)


def _deduplicate(payments):
    """Deja una sola vez cada transacción y anota las repetidas."""
    seen = {}
    notes = []
    for p in payments:
        previous = seen.get(p["transaction_id"])
        if previous is None:
            seen[p["transaction_id"]] = p
            continue
        if previous == p:
            notes.append("Transacción %s repetida: se contó una sola vez" % p["transaction_id"])
        else:
            notes.append("Transacción %s repetida con datos distintos: se usó la primera" % p["transaction_id"])
    return list(seen.values()), notes


def _apply_payment(invoice, payment):
    """Aplica un pago a su factura según su estado y moneda."""
    tx = payment["transaction_id"]
    if payment["status"] == PAYMENT_REJECTED:
        invoice["details"].append("%s rechazado, no cuenta" % tx)
        return
    if payment["status"] not in (PAYMENT_APPROVED, PAYMENT_REFUND):
        invoice["observations"].append("%s con estado desconocido '%s'" % (tx, payment["status"]))
        return
    if payment["currency"] != invoice["currency"]:
        invoice["observations"].append(
            "%s en %s no coincide con la moneda de la factura (%s); no se aplicó"
            % (tx, payment["currency"], invoice["currency"])
        )
        return
    if payment["status"] == PAYMENT_REFUND:
        invoice["collected"] -= abs(payment["amount"])
        invoice["refunded"] = True
        invoice["details"].append("%s reembolso de {:,.2f}".format(abs(payment["amount"])) % tx)
        return
    if payment["amount"] <= 0:
        invoice["observations"].append("%s aprobado con monto no positivo" % tx)
        return
    invoice["collected"] += payment["amount"]
    invoice["fees"] += payment["fee"]
    invoice["transactions"].append(tx)


def _resolve_status(invoice):
    """Decide el estado final de la factura a partir de lo cobrado y sus observaciones."""
    collected = invoice["collected"]
    amount = invoice["amount"]
    invoice["balance"] = max(amount - collected, Decimal("0"))
    if invoice["transactions"]:
        invoice["details"].insert(0, "Aplicados: %s" % ", ".join(invoice["transactions"]))
    if invoice["observations"]:
        return _with_status(invoice, STATUS_OBSERVED, invoice["observations"])
    if collected < 0:
        return _with_status(invoice, STATUS_OBSERVED, ["Reembolsos mayores a lo cobrado"])
    if collected == 0:
        reason = ["Cobro reembolsado en su totalidad"] if invoice["refunded"] else []
        return _with_status(invoice, STATUS_PENDING, reason)
    if collected < amount:
        return _with_status(invoice, STATUS_PARTIAL, [])
    if collected == amount:
        return _with_status(invoice, STATUS_PAID, [])
    return _with_status(invoice, STATUS_OVERPAID, ["Exceso de {:,.2f}".format(collected - amount)])


def _with_status(invoice, status, reasons):
    """Asigna estado y motivos a la factura."""
    invoice["status"] = status
    invoice["details"] = reasons + invoice["details"]
    return invoice


def _currency_totals(invoices, unmatched):
    """Suma por moneda lo facturado, cobrado, comisiones, saldo pendiente y lo no aplicado."""
    totals = {}
    for r in invoices:
        t = totals.setdefault(r["currency"], _empty_total(r["currency"]))
        t["invoiced"] += r["amount"]
        t["collected"] += r["collected"]
        t["fees"] += r["fees"]
        t["pending"] += r["balance"]
    for p in (u for u in unmatched if u["status"] == PAYMENT_APPROVED):
        t = totals.setdefault(p["currency"], _empty_total(p["currency"]))
        t["not_applied"] += p["amount"]
    return [totals[c] for c in sorted(totals)]


def _empty_total(currency):
    """Crea un acumulador vacío de totales para una moneda."""
    zero = Decimal("0")
    return {"currency": currency, "invoiced": zero, "collected": zero, "fees": zero,
            "pending": zero, "not_applied": zero}
