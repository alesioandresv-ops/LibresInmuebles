from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import PaymentKind, PaymentStatus


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: PaymentKind
    status: PaymentStatus
    amount: Decimal
    reference: str
    paid_at: datetime | None
    payer_id: int
    property_id: int | None
    reviewed_by_id: int | None
    reviewed_at: datetime | None
    review_note: str | None
    created_at: datetime


class PaymentAdminOut(PaymentOut):
    property_title: str | None = None
    property_status: str | None = None
    payer_email: str
    payer_name: str
    reviewer_email: str | None = None


class PaymentCreate(BaseModel):
    kind: PaymentKind
    reference: str = Field(min_length=4, max_length=100)
    paid_at: datetime | None = None
    property_id: int | None = None  # requerido para destacado

    @field_validator("reference")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 4:
            raise ValueError("La referencia de la transferencia debe tener al menos 4 caracteres.")
        return v


class PaymentReview(BaseModel):
    approve: bool
    note: str | None = Field(default=None, max_length=500)


class PaymentConfigOut(BaseModel):
    publication_price: Decimal
    featured_price_monthly: Decimal
    alias: str
    cbu: str
    holder_name: str
    holder_cuil: str
    whatsapp: str
