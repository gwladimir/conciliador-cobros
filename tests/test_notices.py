"""Pruebas del servicio de avisos de pago con la base de datos."""

import hashlib
import hmac
import pytest

SECRET = "sudcorp-prueba-2026"
NOTICE_1 = (b'{"transaccion":"TX-90013","referencia":"EC-001-001-000104","moneda":"USD",'
            b'"monto":95.20,"estado":"aprobado","fecha":"2026-11-25"}')
SIGNATURE_1 = "a8e551e20f83ae7355dda46020063f2bd25b8f89227ff51ca001c8a7f6d89c30"
NOTICE_3 = (b'{"transaccion":"TX-90014","referencia":"CO-FE-2047","moneda":"COP",'
            b'"monto":76000,"estado":"aprobado","fecha":"2026-11-26"}')
SIGNATURE_3 = "f8013a32cf5950d670224038755a7aa776ab9dfb526c30b54e828ec0467caaf5"


# ------------------------------------------------------------
# FIXTURES
# ------------------------------------------------------------
@pytest.fixture(scope="module")
def client():
    """Levanta la aplicación con la base SQLite temporal definida en conftest.py."""
    from app import create_app
    return create_app().test_client()


def _post(client, body, signature):
    """Envía un aviso al endpoint."""
    return client.post("/api/avisos", data=body, headers={"X-Firma": signature,
                                                         "Content-Type": "application/json"})


# ------------------------------------------------------------
# TESTS - AVISOS DEL ENUNCIADO
# ------------------------------------------------------------
def test_signature_of_statement_is_valid():
    """La firma del Aviso 1 coincide con el HMAC calculado."""
    assert hmac.new(SECRET.encode(), NOTICE_1, hashlib.sha256).hexdigest() == SIGNATURE_1


def test_notice_flow(client):
    """Aviso 1 aceptado, Aviso 2 duplicado y Aviso 3 rechazado por firma."""
    first = _post(client, NOTICE_1, SIGNATURE_1)
    assert first.status_code == 200
    assert first.json["resultado"] == "aceptado"
    assert first.json["factura"]["estado"] == "Pagada"
    assert first.json["asiento"]["lineas"][0]["debe"] == "95.20"
    second = _post(client, NOTICE_1, SIGNATURE_1)
    assert second.json["resultado"] == "duplicado"
    third = _post(client, NOTICE_3, SIGNATURE_3)
    assert third.status_code == 401
    assert third.json["resultado"] == "rechazado"
    results = [n["resultado"] for n in client.get("/api/avisos").json]
    assert results == ["rechazado", "duplicado", "aceptado"]


def test_missing_signature_is_rejected(client):
    """Un aviso sin firma se rechaza."""
    assert _post(client, NOTICE_1, "").status_code == 401
