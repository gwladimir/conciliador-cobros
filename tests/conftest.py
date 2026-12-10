"""Configuración común de pruebas: base SQLite temporal y clave de la pasarela."""

import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite:///%s" % os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["WEBHOOK_SECRET"] = "sudcorp-prueba-2026"
