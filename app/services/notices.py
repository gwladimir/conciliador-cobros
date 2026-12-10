"""Recepción de avisos de pago de la pasarela: firma, duplicados, registro y asiento contable."""

import hashlib
import hmac
import json
import logging
from datetime import timezone
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError

from app import config
from app.database import Session
from app.models import Notice, Payment
from app.services.csv_reader import normalize_code, parse_amount
from app.services.data_store import SOURCE_NOTICE, current_reconciliation
from app.services.reconciliation import PAYMENT_APPROVED

_logger = logging.getLogger(__name__)

# ------------------------------------------------------------
# CONSTANTS
# ------------------------------------------------------------
RESULT_ACCEPTED = "aceptado"
RESULT_DUPLICATE = "duplicado"
RESULT_REJECTED = "rechazado"
REQUIRED_FIELDS = ("transaccion", "referencia", "moneda", "monto", "estado", "fecha")


# ------------------------------------------------------------
# VALIDATIONS
# ------------------------------------------------------------
def is_valid_signature(raw_body, signature):
    """Calcula el HMAC-SHA256 del cuerpo recibido y lo compara con la firma del encabezado."""
    if not signature or not config.WEBHOOK_SECRET:
        return False
    expected = hmac.new(config.WEBHOOK_SECRET.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.strip().lower())


# ------------------------------------------------------------
# BUSINESS METHODS
# ------------------------------------------------------------
def process_notice(raw_body, signature):
    """Procesa un aviso de pago y devuelve el código HTTP y la respuesta."""
    payload_text = raw_body.decode("utf-8", errors="replace")
    if not is_valid_signature(raw_body, signature):
        return _reject(payload_text, signature, _extract_transaction(raw_body),
                       "Firma inválida: el aviso no se registra", 401)
    data, error = _parse_payload(raw_body)
    if error:
        return _reject(payload_text, signature, None, error, 400)
    transaction_id = normalize_code(data["transaccion"])
    if _already_processed(transaction_id):
        return _duplicate(payload_text, signature, transaction_id)
    session = Session()
    session.add(_build_payment(data, transaction_id))
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        return _duplicate(payload_text, signature, transaction_id)
    response = _accepted_response(data, transaction_id)
    session.add(Notice(transaction_id=transaction_id, payload=payload_text, signature=signature,
                       result=RESULT_ACCEPTED, detail=response["mensaje"]))
    session.commit()
    _logger.info("Aviso %s aceptado", transaction_id)
    return 200, response


def list_notices():
    """Devuelve los avisos recibidos, del más reciente al más antiguo."""
    notices = Session().query(Notice).order_by(Notice.id.desc())
    return [{"id": n.id, "recibido": _local_time(n.received_at), "transaccion": n.transaction_id,
             "resultado": n.result, "detalle": n.detail} for n in notices]


# ------------------------------------------------------------
# PRIVATE HELPERS
# ------------------------------------------------------------
def _local_time(value):
    """Convierte la fecha de recepción guardada en UTC a la zona horaria configurada."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(ZoneInfo(config.DISPLAY_TIMEZONE)).isoformat()


def _parse_payload(raw_body):
    """Lee el JSON del aviso y valida que tenga los campos requeridos."""
    try:
        data = json.loads(raw_body)
    except ValueError:
        return None, "El cuerpo no es un JSON válido"
    if not isinstance(data, dict):
        return None, "El cuerpo debe ser un objeto JSON"
    missing = [f for f in REQUIRED_FIELDS if f not in data]
    if missing:
        return None, "Faltan campos: %s" % ", ".join(missing)
    if parse_amount(str(data["monto"])) is None:
        return None, "Monto inválido"
    return data, None


def _extract_transaction(raw_body):
    """Obtiene el número de transacción del aviso solo para dejarlo en el historial."""
    try:
        data = json.loads(raw_body)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    return normalize_code(str(data.get("transaccion", ""))) or None


def _already_processed(transaction_id):
    """Indica si la transacción ya existe como pago guardado."""
    return Session().query(Payment.id).filter(Payment.transaction_id == transaction_id).first() is not None


def _build_payment(data, transaction_id):
    """Crea el pago a partir del aviso."""
    return Payment(
        transaction_id=transaction_id,
        date=str(data["fecha"]).strip(),
        reference=normalize_code(data["referencia"]),
        currency=normalize_code(data["moneda"]),
        amount=parse_amount(str(data["monto"])),
        status=str(data["estado"]).strip().lower(),
        fee=parse_amount(str(data.get("comision", "0"))) or 0,
        source=SOURCE_NOTICE,
    )


def _accepted_response(data, transaction_id):
    """Arma la respuesta de un aviso aceptado con el asiento contable y el nuevo estado de la factura."""
    reference = normalize_code(data["referencia"])
    invoice = next((i for i in current_reconciliation()["invoices"] if i["number"] == reference), None)
    response = {"resultado": RESULT_ACCEPTED, "transaccion": transaction_id,
                "mensaje": "Aviso %s registrado" % transaction_id}
    if invoice is None:
        response["mensaje"] += "; la referencia %s no existe en facturas, no se genera asiento" % reference
        return response
    response["factura"] = {"numero": invoice["number"], "estado": invoice["status"],
                           "cobrado": "%.2f" % invoice["collected"], "saldo": "%.2f" % invoice["balance"],
                           "detalle": invoice["details"]}
    response["mensaje"] += "; factura %s queda en estado %s" % (invoice["number"], invoice["status"])
    if _generates_entry(data, invoice):
        response["asiento"] = _accounting_entry(data, invoice)
    return response


def _generates_entry(data, invoice):
    """Indica si el aviso genera asiento: aprobado y en la misma moneda de la factura."""
    is_approved = str(data["estado"]).strip().lower() == PAYMENT_APPROVED
    return is_approved and normalize_code(data["moneda"]) == invoice["currency"]


def _accounting_entry(data, invoice):
    """Construye el asiento contable del cobro recibido."""
    amount = "%.2f" % parse_amount(str(data["monto"]))
    concept = "Cobro %s factura %s - %s" % (normalize_code(data["transaccion"]), invoice["number"],
                                            invoice["customer"])
    return {
        "fecha": str(data["fecha"]).strip(),
        "moneda": invoice["currency"],
        "concepto": concept,
        "lineas": [
            {"cuenta": config.ACCOUNT_DEBIT, "debe": amount, "haber": "0.00"},
            {"cuenta": config.ACCOUNT_CREDIT, "debe": "0.00", "haber": amount},
        ],
    }


def _reject(payload_text, signature, transaction_id, reason, status_code):
    """Guarda el aviso como rechazado sin registrar ningún pago."""
    _save_notice(payload_text, signature, transaction_id, RESULT_REJECTED, reason)
    _logger.warning("Aviso rechazado: %s", reason)
    return status_code, {"resultado": RESULT_REJECTED, "mensaje": reason}


def _duplicate(payload_text, signature, transaction_id):
    """Guarda el aviso como duplicado y responde sin volver a procesarlo."""
    reason = "La transacción %s ya fue procesada; no se vuelve a registrar" % transaction_id
    _save_notice(payload_text, signature, transaction_id, RESULT_DUPLICATE, reason)
    return 200, {"resultado": RESULT_DUPLICATE, "transaccion": transaction_id, "mensaje": reason}


def _save_notice(payload_text, signature, transaction_id, result, detail):
    """Registra un aviso en la tabla de avisos recibidos."""
    session = Session()
    session.add(Notice(transaction_id=transaction_id, payload=payload_text, signature=signature,
                       result=result, detail=detail))
    session.commit()
