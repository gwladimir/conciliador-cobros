"""Lectura, validación y limpieza de los archivos CSV de facturas y pagos."""

import csv
import io
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

# ------------------------------------------------------------
# CONSTANTS
# ------------------------------------------------------------
INVOICE_COLUMNS = ("factura", "empresa", "pais", "cliente", "moneda", "monto", "fecha_emision")
PAYMENT_COLUMNS = ("transaccion", "fecha", "referencia", "moneda", "monto", "estado", "comision")
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y")
DELIMITERS = (",", ";", "\t")
BINARY_SIGNATURES = {b"PK\x03\x04": "Excel (.xlsx)", b"%PDF": "PDF", b"\xd0\xcf\x11\xe0": "Excel (.xls)"}


# ------------------------------------------------------------
# VALIDATIONS
# ------------------------------------------------------------
def _row_error(kind, line, row, amount, id_field):
    """Devuelve el motivo por el que una fila no es válida, o None si es válida."""
    if not row[id_field].strip():
        return "%s en línea %s ignorada: falta %s" % (kind, line, id_field)
    if amount is None:
        return "%s en línea %s ignorada: monto inválido '%s'" % (kind, line, row["monto"].strip())
    if not CURRENCY_PATTERN.match(normalize_code(row["moneda"])):
        return "%s en línea %s ignorada: moneda inválida '%s'" % (kind, line, row["moneda"].strip())
    return None


# ------------------------------------------------------------
# BUSINESS METHODS
# ------------------------------------------------------------
def read_invoices(content):
    """Convierte el contenido de facturas.csv en una lista de facturas limpias y otra de errores."""
    rows = _read_rows(content, INVOICE_COLUMNS, "facturas")
    invoices, errors = [], []
    for line, row in rows:
        amount = parse_amount(row["monto"])
        issue_date = parse_date(row["fecha_emision"])
        error = _row_error("Factura", line, row, amount, "factura")
        if error is None and amount <= 0:
            error = "Factura en línea %s ignorada: el monto debe ser mayor a cero" % line
        if error is None and issue_date is None:
            error = "Factura en línea %s ignorada: fecha inválida '%s'" % (line, row["fecha_emision"].strip())
        if error:
            errors.append(error)
            continue
        invoices.append({
            "number": normalize_code(row["factura"]),
            "company": row["empresa"].strip(),
            "country": normalize_code(row["pais"]),
            "customer": row["cliente"].strip(),
            "currency": normalize_code(row["moneda"]),
            "amount": amount,
            "issue_date": issue_date,
        })
    return invoices, errors


def read_payments(content):
    """Convierte el contenido de pagos.csv en una lista de pagos limpios y otra de errores."""
    rows = _read_rows(content, PAYMENT_COLUMNS, "pagos")
    payments, errors = [], []
    for line, row in rows:
        amount = parse_amount(row["monto"])
        payment_date = parse_date(row["fecha"])
        fee = parse_amount(row["comision"]) if row["comision"].strip() else Decimal("0")
        error = _row_error("Pago", line, row, amount, "transaccion")
        if error is None and payment_date is None:
            error = "Pago en línea %s ignorado: fecha inválida '%s'" % (line, row["fecha"].strip())
        if error is None and fee is None:
            error = "Pago en línea %s ignorado: comisión inválida '%s'" % (line, row["comision"].strip())
        if error:
            errors.append(error)
            continue
        payments.append({
            "transaction_id": normalize_code(row["transaccion"]),
            "date": payment_date,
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
    """Convierte un texto en monto decimal; acepta coma decimal y separador de miles."""
    text = (value or "").strip().replace(" ", "")
    if "," in text and "." in text:
        thousands = "," if text.rfind(",") < text.rfind(".") else "."
        text = text.replace(thousands, "")
    elif text.count(",") > 1 or text.count(".") > 1:
        text = text.replace(",", "").replace(".", "")
    text = text.replace(",", ".")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    return amount if amount.is_finite() else None


def parse_date(value):
    """Convierte una fecha AAAA-MM-DD o DD/MM/AAAA a formato AAAA-MM-DD; devuelve None si no es válida."""
    text = (value or "").strip()
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(text, date_format).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


# ------------------------------------------------------------
# PRIVATE HELPERS
# ------------------------------------------------------------
def _read_rows(content, columns, file_label):
    """Lee el CSV detectando codificación y separador, valida columnas y omite líneas vacías."""
    text = _decode(content, file_label)
    header = text.split("\n", 1)[0]
    delimiter = max(DELIMITERS, key=header.count)
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    reader.fieldnames = [(name or "").strip().lower() for name in reader.fieldnames or []]
    missing = [c for c in columns if c not in reader.fieldnames]
    if missing:
        raise ValueError("El archivo de %s no tiene las columnas: %s. Revise que sea el archivo correcto."
                         % (file_label, ", ".join(missing)))
    rows = [(line, {c: row.get(c) or "" for c in columns})
            for line, row in enumerate(reader, start=2)
            if any((v or "").strip() for v in row.values() if isinstance(v, str))]
    if not rows:
        raise ValueError("El archivo de %s no tiene datos." % file_label)
    return rows


def _decode(content, file_label):
    """Convierte el archivo a texto aceptando UTF-8 o la codificación de Excel en Windows."""
    if isinstance(content, str):
        return content.lstrip("﻿")
    file_type = next((name for sig, name in BINARY_SIGNATURES.items() if content.startswith(sig)), None)
    if file_type is not None:
        raise ValueError("El archivo de %s es %s; debe ser CSV. En Excel use Guardar como > CSV."
                         % (file_label, file_type))
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")
