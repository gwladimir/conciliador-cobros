"""Aplicación web del conciliador de cobros."""

import logging

from flask import Flask

from app.database import close_session, init_db


def create_app():
    """Crea la aplicación, prepara la base de datos y registra las rutas."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
    app.json.sort_keys = False
    init_db()
    from app.routes import bp
    from app.services.data_store import seed_if_empty
    seed_if_empty()
    close_session()
    app.register_blueprint(bp)
    app.teardown_appcontext(close_session)
    return app
