"""Rutas HTTP: pantalla web, carga de archivos, resultado.csv y avisos de pago."""

import logging

from flask import Blueprint, Response, jsonify, redirect, render_template, request, url_for

from app.services.data_store import current_reconciliation, load_files
from app.services.notices import list_notices, process_notice
from app.services.reconciliation import build_result_csv

_logger = logging.getLogger(__name__)
bp = Blueprint("main", __name__)


# ------------------------------------------------------------
# ROUTES
# ------------------------------------------------------------
@bp.get("/")
def index():
    """Muestra la conciliación actual y los avisos recibidos."""
    message = request.args.get("mensaje", "")
    return render_template("index.html", result=current_reconciliation(), notices=list_notices(),
                           message=message)


@bp.post("/conciliar")
def upload_files():
    """Recibe facturas.csv y pagos.csv desde el formulario y recalcula la conciliación."""
    invoices_file = request.files.get("facturas")
    payments_file = request.files.get("pagos")
    if not invoices_file or not payments_file or not invoices_file.filename or not payments_file.filename:
        return redirect(url_for("main.index", mensaje="Selecciona los dos archivos: facturas y pagos"))
    try:
        load_files(invoices_file.read(), payments_file.read())
    except (ValueError, UnicodeDecodeError) as error:
        return redirect(url_for("main.index", mensaje="No se pudo leer el archivo: %s" % error))
    return redirect(url_for("main.index", mensaje="Archivos cargados y conciliados"))


@bp.get("/resultado.csv")
def download_result():
    """Descarga el resultado de la conciliación en CSV."""
    content = build_result_csv(current_reconciliation())
    return Response(content.encode("utf-8-sig"), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=resultado.csv"})


@bp.get("/api/conciliacion")
def reconciliation_json():
    """Devuelve la conciliación actual en JSON."""
    return jsonify(_serialize(current_reconciliation()))


@bp.post("/api/avisos")
def receive_notice():
    """Recibe un aviso de pago con la firma en el encabezado X-Firma."""
    status_code, body = process_notice(request.get_data(), request.headers.get("X-Firma"))
    return jsonify(body), status_code


@bp.get("/api/avisos")
def notices_json():
    """Devuelve el historial de avisos recibidos."""
    return jsonify(list_notices())


@bp.get("/health")
def health():
    """Indica que el servicio está activo."""
    return jsonify({"estado": "ok"})


# ------------------------------------------------------------
# ERROR HANDLERS
# ------------------------------------------------------------
@bp.app_errorhandler(Exception)
def handle_unexpected_error(error):
    """Registra el error inesperado y responde 500 sin exponer detalles internos."""
    code = getattr(error, "code", None)
    if isinstance(code, int) and code < 500:
        return jsonify({"mensaje": str(error)}), code
    _logger.exception("Error inesperado")
    return jsonify({"mensaje": "Error interno del servidor"}), 500


# ------------------------------------------------------------
# PRIVATE HELPERS
# ------------------------------------------------------------
def _serialize(value):
    """Convierte montos decimales a texto para responder en JSON."""
    if isinstance(value, dict):
        return {k: _serialize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_serialize(v) for v in value]
    if hasattr(value, "quantize"):
        return "%.2f" % value
    return value
