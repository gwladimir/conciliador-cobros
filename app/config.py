"""Configuración de la aplicación leída desde variables de entorno."""

import os

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///conciliador.db")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(os.path.dirname(__file__)), "data"))
ACCOUNT_DEBIT = os.environ.get("ACCOUNT_DEBIT", "1.1.02 Bancos - Pasarela de pagos")
ACCOUNT_CREDIT = os.environ.get("ACCOUNT_CREDIT", "1.1.03 Cuentas por cobrar clientes")
DISPLAY_TIMEZONE = os.environ.get("DISPLAY_TIMEZONE", "America/Guayaquil")
