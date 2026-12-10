"""Pruebas del conciliador con los archivos del enunciado y casos borde."""

import os

import pytest

from app.services.csv_reader import read_invoices, read_payments
from app.services.reconciliation import reconcile

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")


# ------------------------------------------------------------
# FIXTURES
# ------------------------------------------------------------
@pytest.fixture(scope="module")
def result():
    """Concilia los archivos de ejemplo del enunciado."""
    with open(os.path.join(DATA_DIR, "facturas.csv"), encoding="utf-8") as f:
        invoices, _ = read_invoices(f.read())
    with open(os.path.join(DATA_DIR, "pagos.csv"), encoding="utf-8") as f:
        payments, _ = read_payments(f.read())
    return reconcile(invoices, payments)


def _status(result, number):
    """Devuelve el estado de una factura del resultado."""
    return next(r["status"] for r in result["invoices"] if r["number"] == number)


# ------------------------------------------------------------
# TESTS - ESTADOS DE FACTURAS
# ------------------------------------------------------------
@pytest.mark.parametrize("number, expected", [
    ("EC-001-001-000101", "Pendiente"),
    ("EC-001-001-000102", "Pagada"),
    ("EC-001-001-000103", "Pendiente"),
    ("EC-001-001-000104", "Pendiente"),
    ("CO-FE-2045", "Pagada"),
    ("CO-FE-2046", "Pago en exceso"),
    ("CO-FE-2047", "Pendiente"),
    ("PE-F001-0331", "Pagada"),
    ("PE-F001-0332", "Observada"),
    ("PE-F001-0333", "Pagada"),
])
def test_invoice_status(result, number, expected):
    """Cada factura del enunciado queda con el estado esperado."""
    assert _status(result, number) == expected


def test_unmatched_payment(result):
    """El pago con referencia inexistente se lista aparte."""
    assert [p["transaction_id"] for p in result["unmatched_payments"]] == ["TX-90010"]


def test_duplicate_transaction_counted_once(result):
    """La transacción repetida TX-90005 se cuenta una sola vez."""
    invoice = next(r for r in result["invoices"] if r["number"] == "CO-FE-2045")
    assert invoice["collected"] == 3850000
    assert any("TX-90005" in n for n in result["notes"])


# ------------------------------------------------------------
# TESTS - TOTALES Y CASOS BORDE
# ------------------------------------------------------------
def test_totals_by_currency(result):
    """Los totales por moneda suman lo cobrado, comisiones y saldo pendiente."""
    totals = {t["currency"]: t for t in result["totals"]}
    assert str(totals["USD"]["collected"]) == "480.50"
    assert str(totals["USD"]["pending"]) == "3545.20"
    assert str(totals["PEN"]["fees"]) == "447.00"


def test_partial_payment_and_messy_input():
    """Acepta encabezados con espacios, BOM, comas decimales y referencias en minúsculas."""
    invoices, _ = read_invoices("﻿ Factura ,empresa,pais,cliente,moneda,monto,fecha_emision\n"
                                "A-1,X,EC,Cliente,usd,100,2026-11-01\n\n")
    payments, _ = read_payments("transaccion,fecha,referencia,moneda,monto,estado,comision\n"
                                "T1,2026-11-02, a-1 ,USD,\"40,50\", Aprobado ,1\n")
    result = reconcile(invoices, payments)
    assert result["invoices"][0]["status"] == "Pago parcial"
    assert str(result["invoices"][0]["balance"]) == "59.50"


def test_invalid_rows_are_reported():
    """Las filas con monto inválido se informan y no rompen el proceso."""
    invoices, errors = read_invoices("factura,empresa,pais,cliente,moneda,monto,fecha_emision\n"
                                     "A-1,X,EC,C,USD,abc,2026-11-01\n")
    assert invoices == [] and len(errors) == 1


# ------------------------------------------------------------
# TESTS - VALIDACIÓN DE ARCHIVOS
# ------------------------------------------------------------
INVOICE_HEADER = "factura,empresa,pais,cliente,moneda,monto,fecha_emision\n"
PAYMENT_HEADER = "transaccion,fecha,referencia,moneda,monto,estado,comision\n"


def test_excel_spanish_csv_with_semicolon_and_windows_encoding():
    """Acepta un CSV guardado por Excel en español: separador ';' y codificación Windows."""
    content = ("factura;empresa;pais;cliente;moneda;monto;fecha_emision\n"
               "A-1;Sudcorp Perú;PE;Café SAC;PEN;1.150,50;06/11/2026\n").encode("cp1252")
    invoices, errors = read_invoices(content)
    assert errors == []
    assert invoices[0]["customer"] == "Café SAC"
    assert str(invoices[0]["amount"]) == "1150.50"
    assert invoices[0]["issue_date"] == "2026-11-06"


@pytest.mark.parametrize("text, expected", [
    ("1150.00", "1150.00"), ("1,150.00", "1150.00"), ("1.150,00", "1150.00"),
    ("40,50", "40.50"), ("3,850,000", "3850000"), ("3.850.000", "3850000"), ("-1150.00", "-1150.00"),
])
def test_amount_formats(text, expected):
    """Interpreta montos con coma decimal y separadores de miles."""
    from app.services.csv_reader import parse_amount
    assert str(parse_amount(text)) == expected


@pytest.mark.parametrize("text", ["abc", "", "NaN", "Infinity"])
def test_invalid_amounts(text):
    """Rechaza montos que no son números."""
    from app.services.csv_reader import parse_amount
    assert parse_amount(text) is None


def test_swapped_files_are_rejected():
    """Si se sube pagos.csv en el campo de facturas, se informa que faltan columnas."""
    with pytest.raises(ValueError, match="no tiene las columnas"):
        read_invoices(PAYMENT_HEADER + "TX-1,2026-11-01,A-1,USD,10,aprobado,0\n")


def test_excel_file_is_rejected():
    """Un archivo .xlsx se rechaza pidiendo guardarlo como CSV."""
    with pytest.raises(ValueError, match="debe ser CSV"):
        read_payments(b"PK\x03\x04contenido-binario")


def test_empty_file_is_rejected():
    """Un archivo solo con encabezados se rechaza."""
    with pytest.raises(ValueError, match="no tiene datos"):
        read_payments(PAYMENT_HEADER)


def test_invalid_currency_and_date_rows_are_reported():
    """Las filas con moneda o fecha inválidas se informan y no se procesan."""
    payments, errors = read_payments(PAYMENT_HEADER
                                     + "TX-1,2026-11-01,A-1,DOLAR,10,aprobado,0\n"
                                     + "TX-2,31-31-2026,A-1,USD,10,aprobado,0\n"
                                     + "TX-3,2026-11-01,A-1,USD,10,aprobado,0\n")
    assert [p["transaction_id"] for p in payments] == ["TX-3"]
    assert len(errors) == 2
