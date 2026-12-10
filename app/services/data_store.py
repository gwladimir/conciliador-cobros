"""Carga de facturas y pagos en la base de datos y conciliación desde lo guardado."""

import logging
import os

from app import config
from app.database import Session
from app.models import ImportNote, Invoice, Payment
from app.services.csv_reader import read_invoices, read_payments
from app.services.reconciliation import deduplicate_notes, reconcile

_logger = logging.getLogger(__name__)

# ------------------------------------------------------------
# CONSTANTS
# ------------------------------------------------------------
SOURCE_CSV = "csv"
SOURCE_NOTICE = "aviso"


# ------------------------------------------------------------
# BUSINESS METHODS
# ------------------------------------------------------------
def load_files(invoices_content, payments_content):
    """Reemplaza facturas y pagos de CSV con los archivos recibidos; conserva los pagos por aviso."""
    invoices, invoice_errors = read_invoices(invoices_content)
    payments, payment_errors = read_payments(payments_content)
    session = Session()
    session.query(Payment).filter(Payment.source == SOURCE_CSV).delete()
    session.query(Invoice).delete()
    session.query(ImportNote).delete()
    session.add_all(_unique_invoices(invoices))
    notice_ids = {tx for (tx,) in session.query(Payment.transaction_id)}
    session.add_all(_csv_payments(payments, notice_ids))
    messages = invoice_errors + payment_errors + deduplicate_notes(payments)
    session.add_all([ImportNote(message=m) for m in messages])
    session.commit()
    _logger.info("Archivos cargados: %s facturas, %s pagos", len(invoices), len(payments))
    return messages


def seed_if_empty():
    """Carga los archivos de ejemplo la primera vez que arranca la aplicación."""
    session = Session()
    if session.query(Invoice).first() is not None:
        return
    with open(os.path.join(config.DATA_DIR, "facturas.csv"), encoding="utf-8") as invoices_file, \
            open(os.path.join(config.DATA_DIR, "pagos.csv"), encoding="utf-8") as payments_file:
        load_files(invoices_file.read(), payments_file.read())


def current_reconciliation():
    """Concilia con las facturas y pagos guardados en la base de datos."""
    session = Session()
    invoices = [i.to_dict() for i in session.query(Invoice).order_by(Invoice.number)]
    payments = [p.to_dict() for p in session.query(Payment).order_by(Payment.id)]
    result = reconcile(invoices, payments)
    result["notes"] = [n.message for n in session.query(ImportNote).order_by(ImportNote.id)]
    return result


# ------------------------------------------------------------
# PRIVATE HELPERS
# ------------------------------------------------------------
def _unique_invoices(invoices):
    """Crea los registros de facturas sin repetir números."""
    unique = {i["number"]: i for i in reversed(invoices)}
    return [Invoice(**i) for i in unique.values()]


def _csv_payments(payments, existing_ids):
    """Crea los registros de pagos del CSV una sola vez por transacción."""
    records = {}
    for p in payments:
        if p["transaction_id"] in existing_ids or p["transaction_id"] in records:
            continue
        records[p["transaction_id"]] = Payment(source=SOURCE_CSV, **p)
    return list(records.values())
