"""Modelos de base de datos: facturas, pagos y avisos recibidos."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utc_now():
    """Devuelve la fecha y hora actual en UTC."""
    return datetime.now(timezone.utc)


class Invoice(Base):
    """Factura emitida por una empresa del grupo."""

    __tablename__ = "invoices"

    # ------------------------------------------------------------
    # COLUMNS
    # ------------------------------------------------------------
    number: Mapped[str] = mapped_column(String(40), primary_key=True)
    company: Mapped[str] = mapped_column(String(120))
    country: Mapped[str] = mapped_column(String(2))
    customer: Mapped[str] = mapped_column(String(160))
    currency: Mapped[str] = mapped_column(String(3))
    amount: Mapped[float] = mapped_column(Numeric(18, 2))
    issue_date: Mapped[str] = mapped_column(String(10))

    # ------------------------------------------------------------
    # BUSINESS METHODS
    # ------------------------------------------------------------
    def to_dict(self):
        """Convierte la factura al formato que usa el conciliador."""
        return {"number": self.number, "company": self.company, "country": self.country,
                "customer": self.customer, "currency": self.currency, "amount": self.amount,
                "issue_date": self.issue_date}


class Payment(Base):
    """Cobro de la pasarela, cargado desde CSV o recibido por aviso."""

    __tablename__ = "payments"

    # ------------------------------------------------------------
    # COLUMNS
    # ------------------------------------------------------------
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    transaction_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    date: Mapped[str] = mapped_column(String(10))
    reference: Mapped[str] = mapped_column(String(40), index=True)
    currency: Mapped[str] = mapped_column(String(3))
    amount: Mapped[float] = mapped_column(Numeric(18, 2))
    status: Mapped[str] = mapped_column(String(20))
    fee: Mapped[float] = mapped_column(Numeric(18, 2), default=0)
    source: Mapped[str] = mapped_column(String(10))

    # ------------------------------------------------------------
    # BUSINESS METHODS
    # ------------------------------------------------------------
    def to_dict(self):
        """Convierte el pago al formato que usa el conciliador."""
        return {"transaction_id": self.transaction_id, "date": self.date, "reference": self.reference,
                "currency": self.currency, "amount": self.amount, "status": self.status, "fee": self.fee}


class Notice(Base):
    """Registro de cada aviso de pago recibido y su resultado."""

    __tablename__ = "payment_notices"

    # ------------------------------------------------------------
    # COLUMNS
    # ------------------------------------------------------------
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now)
    transaction_id: Mapped[str] = mapped_column(String(40), nullable=True, index=True)
    payload: Mapped[str] = mapped_column(Text)
    signature: Mapped[str] = mapped_column(String(128), nullable=True)
    result: Mapped[str] = mapped_column(String(20))
    detail: Mapped[str] = mapped_column(Text)


class ImportNote(Base):
    """Observación encontrada al cargar los archivos, como transacciones repetidas."""

    __tablename__ = "import_notes"

    # ------------------------------------------------------------
    # COLUMNS
    # ------------------------------------------------------------
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    message: Mapped[str] = mapped_column(Text)
