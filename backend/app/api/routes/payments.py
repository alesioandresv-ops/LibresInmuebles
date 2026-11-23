from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff, get_current_user
from app.core.database import get_db
from app.models import Payment, User
from app.models.enums import PaymentStatus
from app.schemas.payment import (
    PaymentAdminOut,
    PaymentConfigOut,
    PaymentCreate,
    PaymentOut,
    PaymentReview,
)
from app.schemas.property import Paginated
from app.services.payment_service import PaymentService

router = APIRouter(tags=["payments"])


def _admin_out(p: Payment) -> PaymentAdminOut:
    return PaymentAdminOut(
        id=p.id,
        kind=p.kind,
        status=p.status,
        amount=p.amount,
        reference=p.reference,
        paid_at=p.paid_at,
        payer_id=p.payer_id,
        property_id=p.property_id,
        reviewed_by_id=p.reviewed_by_id,
        reviewed_at=p.reviewed_at,
        review_note=p.review_note,
        created_at=p.created_at,
        property_title=p.property_ref.title if p.property_ref is not None else None,
        property_status=p.property_ref.status.value if p.property_ref is not None else None,
        payer_email=p.payer.email,
        payer_name=f"{p.payer.first_name} {p.payer.last_name}",
        reviewer_email=p.reviewer.email if p.reviewer else None,
    )


@router.get("/payments/config", response_model=PaymentConfigOut, summary="Datos de cuenta y precios para pagar")
def payment_config() -> PaymentConfigOut:
    return PaymentConfigOut(**PaymentService.config())


@router.post(
    "/payments",
    response_model=PaymentOut,
    status_code=201,
    summary="Registrar transferencia de destacado (publicar es gratis)",
)
def declare_payment(
    data: PaymentCreate,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaymentOut:
    payment = PaymentService(db).create(current, data.property_id, data)
    return PaymentOut.model_validate(payment)


@router.get("/payments/mine", response_model=list[PaymentOut], summary="Mis pagos declarados")
def my_payments(
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PaymentOut]:
    return [PaymentOut.model_validate(p) for p in PaymentService(db).mine(current)]


@router.get("/payments", response_model=Paginated[PaymentAdminOut], summary="Cola de pagos (staff)")
def list_payments(
    status: PaymentStatus | None = None,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    _: User = Depends(get_current_staff),
    db: Session = Depends(get_db),
) -> Paginated[PaymentAdminOut]:
    items, total = PaymentService(db).list_all(status, page, limit)
    return Paginated(
        items=[_admin_out(p) for p in items],
        total=total,
        page=page,
        limit=limit,
        total_pages=(total + limit - 1) // limit if total else 0,
    )


@router.patch("/payments/{payment_id}/review", response_model=PaymentAdminOut, summary="Aprobar o rechazar pago (staff)")
def review_payment(
    payment_id: int,
    data: PaymentReview,
    staff: User = Depends(get_current_staff),
    db: Session = Depends(get_db),
) -> PaymentAdminOut:
    payment = PaymentService(db).review(payment_id, staff, data.approve, data.note)
    return _admin_out(payment)
