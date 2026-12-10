"""Uso por consola: python -m app.cli facturas.csv pagos.csv [-o resultado.csv]."""

import argparse
import logging
import sys

from app.services.csv_reader import read_invoices, read_payments
from app.services.reconciliation import build_result_csv, reconcile

_logger = logging.getLogger("conciliador")


def main(argv=None):
    """Concilia dos archivos CSV y escribe resultado.csv sin necesidad de base de datos."""
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    parser = argparse.ArgumentParser(description="Conciliador de cobros contra facturas")
    parser.add_argument("facturas")
    parser.add_argument("pagos")
    parser.add_argument("-o", "--salida", default="resultado.csv")
    args = parser.parse_args(argv)
    with open(args.facturas, encoding="utf-8-sig") as invoices_file, \
            open(args.pagos, encoding="utf-8-sig") as payments_file:
        invoices, invoice_errors = read_invoices(invoices_file.read())
        payments, payment_errors = read_payments(payments_file.read())
    result = reconcile(invoices, payments)
    result["notes"] = invoice_errors + payment_errors + result["notes"]
    with open(args.salida, "w", encoding="utf-8", newline="") as output:
        output.write(build_result_csv(result))
    for r in result["invoices"]:
        _logger.info("%-20s %-15s %s", r["number"], r["status"], " | ".join(r["details"]))
    for t in result["totals"]:
        _logger.info("%s cobrado=%.2f comisiones=%.2f pendiente=%.2f", t["currency"], t["collected"],
                     t["fees"], t["pending"])
    _logger.info("Resultado guardado en %s", args.salida)


if __name__ == "__main__":
    main()
