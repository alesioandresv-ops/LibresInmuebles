from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import PaymentKind, PaymentStatus


class Payment(Base):
    """Pago por transferencia (alias/CBU), confirmado manualmente por staff.

    - kind=PUBLICATION: registro HISTÓRICO de cobros anteriores (ya reembolsados).
      No habilita publicaciones ni genera créditos: publicar es gratis.
    - kind=FEATURED: pago mensual que activa/renueva el destacado de una propiedad
      (único concepto payable vigente).
    """

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)

    kind: Mapped[PaymentKind] = mapped_column(
        Enum(PaymentKind, values_callable=lambda e: [m.value for m in e], name="payment_kind"),
        nullable=False,
    )
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus, values_callable=lambda e: [m.value for m in e], name="payment_status"),
        nullable=False,
        default=PaymentStatus.PENDING,
        index=True,
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    # Transferencia declarada por el dueño
    reference: Mapped[str] = mapped_column(String(100), nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Quién y qué. property_id es NULL para el crédito de publicación aún no usado:
    # se declara el pago ANTES de publicar y al crear la propiedad se consume ese crédito.
    payer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    property_id: Mapped[int | None] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"), nullable=True, index=True
    )

    # Resolución del staff
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    payer: Mapped["User"] = relationship(foreign_keys=[payer_id])
    reviewer: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by_id])
    property_ref: Mapped["Property | None"] = relationship(back_populates="payments")

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payments_amount_positive"),
        CheckConstraint("length(reference) >= 4", name="ck_payments_reference_min_length"),
        Index("ix_payments_property_kind", "property_id", "kind"),
    )
