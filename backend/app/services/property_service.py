import logging
from datetime import datetime, timedelta, timezone

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    PaymentRequiredError,
    ResourceNotFoundError,
)
from app.models import Payment, Property, PropertyImage, User
from app.models.enums import PaymentKind, PaymentStatus, PublicationReviewStatus, UserRole
from app.repositories.property_repository import PropertyRepository, PropertySearchParams
from app.schemas.property import PropertyCreate, PropertyUpdate
from app.services.storage_service import StorageService

logger = logging.getLogger("libreinmuebles")


class PropertyService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = PropertyRepository(db)
        self.storage = StorageService()

    @staticmethod
    def _ensure_owner_role(user: User) -> None:
        # El staff también puede publicar (por ejemplo, para cargar inmuebles de prueba
        # o de clientes que lo autorizan).
        if user.role != UserRole.OWNER and not user.is_staff:
            raise ForbiddenError(
                "Solo propietarios pueden publicar. Activá tu perfil de Dueño Directo para publicar tu inmueble."
            )

    @staticmethod
    def _ensure_owner(user: User, prop: Property) -> None:
        if prop.owner_id != user.id:
            raise ForbiddenError("No tenés permisos sobre esta propiedad.")

    @staticmethod
    def _can_set_owner_name(user: User) -> bool:
        return user.email.strip().lower() == get_settings().institutional_email_normalized

    def _available_credit(self, user_id: int) -> Payment | None:
        """Crédito de publicación aprobado y todavía sin asignar a una propiedad."""
        return self.db.execute(
            select(Payment)
            .where(
                Payment.payer_id == user_id,
                Payment.kind == PaymentKind.PUBLICATION,
                Payment.status == PaymentStatus.APPROVED,
                Payment.property_id.is_(None),
            )
            .order_by(Payment.created_at.asc(), Payment.id.asc())
        ).scalars().first()

    def _consume_credit(self, user: User, prop: Property) -> None:
        if not get_settings().payments_required:
            return
        credit = self._available_credit(user.id)
        if credit is None:
            raise PaymentRequiredError(
                "No tenés un pago de publicación acreditado. Registrá la transferencia "
                "desde la pantalla de pago y esperá la verificación para publicar."
            )
        credit.property_id = prop.id
        prop.publication_paid = True

    def _get_or_404(self, property_id: int) -> Property:
        prop = self.repo.get_by_id(property_id)
        if prop is None:
            raise ResourceNotFoundError("Propiedad no encontrada.")
        return prop

    def search(self, p: PropertySearchParams) -> tuple[list[Property], int]:
        if p.price_min is not None and p.price_max is not None and p.price_min > p.price_max:
            raise BadRequestError("El precio mínimo no puede superar el máximo.")
        return self.repo.search(p)

    def create(self, user: User, data: PropertyCreate) -> Property:
        self._ensure_owner_role(user)
        # Monetización: publicar consume un crédito de publicación con pago APROBADO.
        # Si no hay crédito aprobado disponible, la publicación se rechaza (402).
        payload = data.model_dump()
        if not self._can_set_owner_name(user):
            payload["owner_name"] = None
        prop = self.repo.create(owner_id=user.id, payload=payload)
        if get_settings().publication_review_required:
            prop.review_status = PublicationReviewStatus.PENDING
            prop.review_note = None
        else:
            prop.review_status = PublicationReviewStatus.APPROVED
        self._consume_credit(user, prop)
        self.db.commit()
        self.db.refresh(prop)
        return prop

    def update(self, user: User, property_id: int, data: PropertyUpdate) -> Property:
        prop = self._get_or_404(property_id)
        self._ensure_owner(user, prop)
        payload = data.model_dump(exclude_unset=True)
        if not self._can_set_owner_name(user):
            payload.pop("owner_name", None)
        if not payload:
            raise BadRequestError("No se enviaron campos para actualizar.")
        # Si el owner corrige una publicación rechazada, vuelve a la cola de revisión
        # (y si el crédito había sido devuelto, se vuelve a consumir para que no pueda
        # usarse en una segunda publicación gratis).
        if (
            get_settings().publication_review_required
            and prop.review_status == PublicationReviewStatus.REJECTED
            and any(key not in {"status"} for key in payload)
        ):
            if not prop.publication_paid:
                self._consume_credit(user, prop)
            payload["review_status"] = PublicationReviewStatus.PENDING
            payload["review_note"] = None
        return self.repo.update(prop, payload=payload)

    def delete(self, user: User, property_id: int) -> None:
        prop = self._get_or_404(property_id)
        self._ensure_owner(user, prop)
        for image in prop.images:
            self.storage.delete(image.url)
        self.repo.delete(prop)
        self._cleanup_dir(property_id)

    def mine(self, user: User) -> list[Property]:
        return self.repo.by_owner(user.id)

    @staticmethod
    def _cleanup_dir(property_id: int) -> None:
        try:
            StorageService().delete_property_dir(property_id)
        except OSError:  # pragma: no cover - limpieza best-effort
            logger.warning("No se pudo limpiar el directorio de la propiedad %s", property_id)

    def change_status(self, user: User, property_id: int, status) -> Property:
        prop = self._get_or_404(property_id)
        if not user.is_staff and prop.owner_id != user.id:
            raise ForbiddenError("No tenés permisos sobre esta propiedad.")
        return self.repo.update(prop, payload={"status": status})

    # ------------------------------------------------------------- staff

    def review(self, property_id: int, staff: User, approve: bool, note: str | None) -> Property:
        """Aprueba o rechaza el CONTENIDO de una publicación (distinto de destacar)."""
        if not staff.is_staff:
            raise ForbiddenError("Necesitás permisos de moderación.")
        prop = self._get_or_404(property_id)
        target = PublicationReviewStatus.APPROVED if approve else PublicationReviewStatus.REJECTED
        if prop.review_status == target:
            raise ConflictError(
                "La publicación ya está aprobada." if approve else "La publicación ya está rechazada."
            )

        prop.review_status = target
        prop.review_note = None if approve else (note or None)

        if not approve:
            # Al rechazar, devolvemos el crédito de publicación para que el dueño
            # pueda corregir y volver a publicar sin pagar dos veces.
            credit = self.db.execute(
                select(Payment).where(
                    Payment.property_id == prop.id,
                    Payment.kind == PaymentKind.PUBLICATION,
                    Payment.status == PaymentStatus.APPROVED,
                )
            ).scalars().first()
            if credit is not None:
                credit.property_id = None
                prop.publication_paid = False

        self.db.commit()
        self.db.refresh(prop)
        return prop

    def set_featured(self, property_id: int, staff: User, featured: bool, days: int = 30) -> Property:
        """Activa/renueva o quita el destacado sin tocar el estado de revisión."""
        if not staff.is_staff:
            raise ForbiddenError("Necesitás permisos de moderación.")
        prop = self._get_or_404(property_id)

        if not featured:
            prop.featured_until = None
        else:
            now = datetime.now(timezone.utc)
            base = prop.featured_until
            if base is not None and base.tzinfo is None:
                base = base.replace(tzinfo=timezone.utc)
            start = base if base is not None and base > now else now
            prop.featured_until = start + timedelta(days=days)

        self.db.commit()
        self.db.refresh(prop)
        return prop

    def admin_list(self, review_status, status, featured_only: bool, q: str | None, page: int, limit: int):
        return self.repo.admin_list(review_status, status, featured_only, q, page, limit)

    def add_image(self, user: User, property_id: int, file: UploadFile) -> PropertyImage:
        prop = self._get_or_404(property_id)
        self._ensure_owner(user, prop)
        url = self.storage.save(file, property_id)
        is_primary = len(prop.images) == 0
        image = PropertyImage(property_id=prop.id, url=url, orden=len(prop.images), is_primary=is_primary)
        self.db.add(image)
        self.db.commit()
        self.db.refresh(image)
        return image

    def set_primary(self, user: User, property_id: int, image_id: int) -> PropertyImage:
        prop = self._get_or_404(property_id)
        self._ensure_owner(user, prop)
        image = self.repo.get_image(property_id, image_id)
        if image is None:
            raise ResourceNotFoundError("Imagen no encontrada.")
        self.db.query(PropertyImage).filter(PropertyImage.property_id == property_id).update(
            {"is_primary": False}
        )
        image.is_primary = True
        self.db.commit()
        self.db.refresh(image)
        return image

    def remove_image(self, user: User, property_id: int, image_id: int) -> None:
        prop = self._get_or_404(property_id)
        self._ensure_owner(user, prop)
        image = self.repo.get_image(property_id, image_id)
        if image is None:
            raise ResourceNotFoundError("Imagen no encontrada.")
        was_primary = image.is_primary
        url = image.url
        self.db.delete(image)
        self.db.flush()
        if was_primary:
            next_image = (
                self.db.query(PropertyImage)
                .filter(PropertyImage.property_id == property_id)
                .order_by(PropertyImage.orden)
                .first()
            )
            if next_image is not None:
                next_image.is_primary = True
        self.db.commit()
        try:
            self.storage.delete(url)
        except OSError:  # pragma: no cover - limpieza best-effort
            logger.warning("No se pudo eliminar el archivo de imagen %s", url)