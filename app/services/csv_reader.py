"""Lectura y limpieza de los archivos CSV de facturas y pagos."""

import csv
import io
from decimal import Decimal, InvalidOperation

# ------------------------------------------------------------
# CONSTANTS
# ------------------------------------------------------------
INVOICE_COLUMNS = ("factura", "empresa", "pais", "cliente", "moneda", "monto", "fecha_emision")
PAYMENT_COLUMNS = ("transaccion", "fecha", "referencia", "moneda", "monto", "estado", "comision")


# ------------------------------------------------------------
# BUSINESS METHODS
# ------------------------------------------------------------
def read_invoices(content):
    """Convierte el contenido de facturas.csv en una lista de facturas limpias y otra de errores."""
    rows, errors = _read_rows(content, INVOICE_COLUMNS)
    invoices = []
    for line, row in rows:
        amount = parse_amount(row["monto"])
        if not row["factura"] or amount is None or amount <= 0:
            errors.append("Factura en línea %s ignorada: número o monto inválido" % line)
            continue
        invoices.append({
            "number": normalize_code(row["factura"]),
            "company": row["empresa"].strip(),
            "country": normalize_code(row["pais"]),
            "customer": row["cliente"].strip(),
            "currency": normalize_code(row["moneda"]),
            "amount": amount,
            "issue_date": row["fecha_emision"].strip(),
        })
    return invoices, errors


def read_payments(content):
    """Convierte el contenido de pagos.csv en una lista de pagos limpios y otra de errores."""
    rows, errors = _read_rows(content, PAYMENT_COLUMNS)
    payments = []
    for line, row in rows:
        amount = parse_amount(row["monto"])
        fee = parse_amount(row["comision"]) or Decimal("0")
        if not row["transaccion"] or amount is None:
            errors.append("Pago en línea %s ignorado: transacción o monto inválido" % line)
            continue
        payments.append({
            "transaction_id": normalize_code(row["transaccion"]),
            "date": row["fecha"].strip(),
            "reference": normalize_code(row["referencia"]),
            "currency": normalize_code(row["moneda"]),
            "amount": amount,
            "status": row["estado"].strip().lower(),
            "fee": fee,
        })
    return payments, errors


def normalize_code(value):
    """Quita espacios y pasa a mayúsculas códigos como referencias, monedas o transacciones."""
    return (value or "").strip().upper()


def parse_amount(value):
    """Convierte un texto en monto decimal; devuelve None si no es un número válido."""
    text = (value or "").strip().replace(" ", "")
    if "," in text and "." not in text:
        text = text.replace(",", ".")
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


# ------------------------------------------------------------
# PRIVATE HELPERS
# ------------------------------------------------------------
def _read_rows(content, columns):
    """Lee un CSV tolerando BOM, mayúsculas y espacios en encabezados, y omite líneas vacías."""
    if isinstance(content, bytes):
        content = content.decode("utf-8-sig")
    content = content.lstrip("﻿")
    reader = csv.DictReader(io.StringIO(content))
    reader.fieldnames = [(name or "").strip().lower() for name in reader.fieldnames or []]
    missing = [c for c in columns if c not in reader.fieldnames]
    if missing:
        raise ValueError("Faltan columnas en el archivo: %s" % ", ".join(missing))
    rows = []
    for line, row in enumerate(reader, start=2):
        if not any((v or "").strip() for v in row.values() if isinstance(v, str)):
            continue
        rows.append((line, {c: row.get(c) or "" for c in columns}))
    return rows, []
