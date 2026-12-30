from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, ResourceNotFoundError
from app.models import Payment, Property, User
from app.models.enums import PaymentKind, PaymentStatus
from app.schemas.payment import PaymentCreate


FEATURED_DAYS = 30


class PaymentService:
    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------ config

    @staticmethod
    def config() -> dict:
        s = get_settings()
        return {
            "publication_price": s.payment_publication_price,
            "featured_price_monthly": s.payment_featured_price_monthly,
            "alias": s.payment_alias,
            "cbu": s.payment_cbu,
            "holder_name": s.payment_holder_name,
            "holder_cuil": s.payment_holder_cuil,
            "whatsapp": s.payment_whatsapp,
        }

    # ------------------------------------------------------------------ helpers

    def get_property_for_owner(self, user: User, property_id: int) -> Property:
        prop = self.db.get(Property, property_id)
        if prop is None:
            raise ResourceNotFoundError("Propiedad no encontrada.")
        if prop.owner_id != user.id and not user.is_staff:
            raise ForbiddenError("No tenés permisos sobre esta propiedad.")
        return prop

    # ------------------------------------------------------------------ creación

    def create(self, user: User, property_id: int | None, data: PaymentCreate) -> Payment:
        s = get_settings()

        if data.kind == PaymentKind.PUBLICATION:
            # Crédito de publicación: se declara ANTES de crear la propiedad.
            # No puede haber otro crédito sin usar ni pendiente de consumo.
            unused = self.db.execute(
                select(Payment).where(
                    Payment.payer_id == user.id,
                    Payment.kind == PaymentKind.PUBLICATION,
                    Payment.property_id.is_(None),
                    Payment.status.in_([PaymentStatus.PENDING, PaymentStatus.APPROVED]),
                )
            ).scalar_one_or_none()
            if unused is not None:
                raise ConflictError(
                    "Ya tenés un pago de publicación registrado"
                    + (" y aprobado, esperando tu publicación." if unused.status == PaymentStatus.APPROVED
                       else ", pendiente de verificación.")
                )
            amount = s.payment_publication_price
            prop = None
        else:
            # Destacado: siempre sobre una publicación propia.
            if property_id is None:
                raise BadRequestError("El pago de destacado requiere una publicación.")
            prop = self.get_property_for_owner(user, property_id)
            amount = s.payment_featured_price_monthly

        payment = Payment(
            kind=data.kind,
            status=PaymentStatus.PENDING,
            amount=amount,
            reference=data.reference,
            paid_at=data.paid_at,
            payer_id=user.id,
            property_id=prop.id if prop is not None else None,
        )
        self.db.add(payment)
        self.db.commit()
        self.db.refresh(payment)
        return payment

    # ------------------------------------------------------------------ staff

    def review(self, payment_id: int, staff: User, approve: bool, note: str | None) -> Payment:
        payment = self.db.get(Payment, payment_id)
        if payment is None:
            raise ResourceNotFoundError("Pago no encontrado.")
        if payment.status != PaymentStatus.PENDING:
            raise ConflictError("Este pago ya fue revisado.")

        payment.status = PaymentStatus.APPROVED if approve else PaymentStatus.REJECTED
        payment.reviewed_by_id = staff.id
        payment.reviewed_at = datetime.now(timezone.utc)
        payment.review_note = note

        if approve:
            if payment.property_id is not None:
                prop = self.db.get(Property, payment.property_id)
                # Solo el destacado tiene efecto operativo. Los pagos de
                # publicación son registro histórico y no modifican la propiedad.
                if prop is not None and payment.kind == PaymentKind.FEATURED:
                    # Renovación: si sigue vigente, se suma un mes desde la fecha actual.
                    base = prop.featured_until
                    now = datetime.now(timezone.utc)
                    if base is not None:
                        # SQLite puede devolver datetimes naive: normalizar a aware.
                        if base.tzinfo is None:
                            base = base.replace(tzinfo=timezone.utc)
                        if base > now:
                            prop.featured_until = base + timedelta(days=FEATURED_DAYS)
                        else:
                            prop.featured_until = now + timedelta(days=FEATURED_DAYS)
                    else:
                        prop.featured_until = now + timedelta(days=FEATURED_DAYS)

        self.db.commit()
        self.db.refresh(payment)
        return payment

    def list_all(self, status: PaymentStatus | None, page: int, limit: int):
        stmt = (
            select(Payment)
            .options(
                joinedload(Payment.payer),
                joinedload(Payment.property_ref),
                joinedload(Payment.reviewer),
            )
            .order_by(Payment.created_at.desc(), Payment.id.desc())
        )
        count_stmt = select(Payment)
        if status is not None:
            stmt = stmt.where(Payment.status == status)
            count_stmt = count_stmt.where(Payment.status == status)
        total = self.db.execute(select(func.count()).select_from(count_stmt.subquery())).scalar_one()
        items = list(self.db.execute(stmt.offset((page - 1) * limit).limit(limit)).scalars())
        return items, total

    # ------------------------------------------------------------------ dueño

    def mine(self, user: User):
        return list(
            self.db.execute(
                select(Payment).where(Payment.payer_id == user.id).order_by(Payment.created_at.desc())
            ).scalars()
        )
