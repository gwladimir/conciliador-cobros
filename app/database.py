"""Conexión a la base de datos con SQLAlchemy."""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, scoped_session, sessionmaker

from app import config

# ------------------------------------------------------------
# CONSTANTS
# ------------------------------------------------------------
engine = create_engine(config.DATABASE_URL, pool_pre_ping=True)
Session = scoped_session(sessionmaker(bind=engine, expire_on_commit=False))


class Base(DeclarativeBase):
    """Clase base de los modelos."""


# ------------------------------------------------------------
# BUSINESS METHODS
# ------------------------------------------------------------
def init_db():
    """Crea las tablas si no existen."""
    from app import models
    models.Base.metadata.create_all(engine)


def close_session(_exception=None):
    """Cierra la sesión al terminar cada petición HTTP."""
    Session.remove()
