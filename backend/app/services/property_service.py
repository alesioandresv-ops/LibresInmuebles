import hashlib
import logging
from datetime import datetime, timedelta, timezone

from fastapi import UploadFile
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    ResourceNotFoundError,
)
from app.core.phones import normalize_phone
from app.models import Inquiry, InquiryReply, Payment, Property, PropertyImage, Report, User
from app.models.enums import (
    PropertyStatus,
    PublicationReviewStatus,
    UserRole,
)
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
        if not user.is_staff and (not user.declaration_titular or not user.has_title_or_authorization):
            raise ForbiddenError(
                "Para publicar tenés que declarar que sos dueño directo y que poseés "
                "el título de propiedad o la autorización para ofrecer el inmueble."
            )

    @staticmethod
    def _ensure_owner(user: User, prop: Property) -> None:
        if prop.owner_id != user.id:
            raise ForbiddenError("No tenés permisos sobre esta propiedad.")

    @staticmethod
    def _can_set_owner_name(user: User) -> bool:
        return user.email.strip().lower() == get_settings().institutional_email_normalized

    @staticmethod
    def _ensure_phone_allowed(value: str | None) -> None:
        settings = get_settings()
        if normalize_phone(value) in settings.blocked_phone_numbers_set:
            raise BadRequestError(
                "Ese número pertenece a una inmobiliaria. LibreInmuebles es solo para dueños directos."
            )

    def _exceeds_publish_limit(self, user: User) -> bool:
        """¿El usuario ya alcanzó (o superó) el límite de publicaciones vigentes?

        Solo a quien excede el límite se le revisa manualmente la publicación
        (anti-spam / detección de inmobiliarias). Las publicaciones dentro del
        límite se publican al instante: el bloqueo de inmobiliarias, la declaración
        jurada y el anti-duplicados ya corrieron antes.
        """
        settings = get_settings()
        if user.is_staff or user.email.strip().lower() == settings.institutional_email_normalized:
            return False
        return self._active_count(user.id) >= settings.max_active_properties

    def _active_count(self, user_id: int, exclude_property_id: int | None = None) -> int:
        stmt = select(func.count()).select_from(Property).where(
            Property.owner_id == user_id,
            Property.status.in_((PropertyStatus.AVAILABLE, PropertyStatus.NEGOTIATION)),
            Property.review_status != PublicationReviewStatus.REJECTED,
        )
        if exclude_property_id is not None:
            stmt = stmt.where(Property.id != exclude_property_id)
        return self.db.execute(stmt).scalar_one()

    def _ensure_no_duplicate_listing(
        self, owner_id: int, payload: dict, exclude_property_id: int | None = None
    ) -> None:
        """Bloquea avisos repetidos por título (mismo dueño) o por contacto (otro dueño).

        Filtra en SQL para no traer toda la tabla `properties` a memoria en cada alta
        o edición: título solo entre publicaciones del propio dueño, y teléfono con
        pre-filtro por fragmentos de dígitos seguido de comparación normalizada exacta.
        """
        title = " ".join((payload.get("title") or "").split()).casefold()
        phone = normalize_phone(payload.get("contact_whatsapp"))
        active_filter = (
            Property.status.in_((PropertyStatus.AVAILABLE, PropertyStatus.NEGOTIATION)),
            Property.review_status != PublicationReviewStatus.REJECTED,
        )

        if title:
            title_stmt = (
                select(Property.title)
                .where(Property.owner_id == owner_id, *active_filter)
            )
            if exclude_property_id is not None:
                title_stmt = title_stmt.where(Property.id != exclude_property_id)
            for (existing_title,) in self.db.execute(title_stmt).all():
                if " ".join(existing_title.split()).casefold() == title:
                    raise ConflictError("Ya tenés una publicación vigente con ese mismo título.")

        if phone:
            phone_stmt = (
                select(Property.contact_whatsapp)
                .where(
                    Property.owner_id != owner_id,
                    Property.contact_whatsapp.is_not(None),
                    or_(
                        Property.contact_whatsapp.like(f"%{phone[-6:]}%"),
                        Property.contact_whatsapp.like(f"%{phone[-4:]}%"),
                        Property.contact_whatsapp.like(f"%{phone[-2:]}%"),
                    ),
                    *active_filter,
                )
            )
            if exclude_property_id is not None:
                phone_stmt = phone_stmt.where(Property.id != exclude_property_id)
            for (existing_whatsapp,) in self.db.execute(phone_stmt).all():
                if normalize_phone(existing_whatsapp) == phone:
                    raise ConflictError(
                        "Ese número de WhatsApp ya aparece en otra publicación. "
                        "Cada dueño publica sus propios inmuebles."
                    )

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
        settings = get_settings()
        over_limit = self._exceeds_publish_limit(user)
        if over_limit and not settings.publication_review_required:
            # Sin revisión manual activa, el límite sigue siendo un bloqueo duro.
            raise ConflictError(
                f"Podés tener hasta {settings.max_active_properties} publicaciones vigentes. "
                "Marcá una como vendida, alquilada o finalizada para publicar otra."
            )
        payload = data.model_dump()
        self._ensure_phone_allowed(payload.get("contact_whatsapp"))
        self._ensure_no_duplicate_listing(user.id, payload)
        if not self._can_set_owner_name(user):
            payload["owner_name"] = None
        prop = self.repo.create(owner_id=user.id, payload=payload)
        # Publicación inmediata salvo que el usuario ya esté en el límite: en ese caso
        # pasa a cola de revisión (anti-spam / detección de inmobiliarias) y queda
        # oculta hasta que el staff la apruebe.
        if settings.publication_review_required and over_limit:
            prop.review_status = PublicationReviewStatus.PENDING
            prop.review_note = None
        else:
            prop.review_status = PublicationReviewStatus.APPROVED
        # Un único commit: si falla cualquier validación, no queda una fila huérfana.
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
        if "contact_whatsapp" in payload:
            self._ensure_phone_allowed(payload["contact_whatsapp"])
        self._ensure_no_duplicate_listing(
            prop.owner_id,
            {
                "title": payload.get("title", prop.title),
                "contact_whatsapp": payload.get("contact_whatsapp", prop.contact_whatsapp),
            },
            exclude_property_id=prop.id,
        )
        # Si el owner corrige una publicación rechazada: vuelve a la cola de revisión
        # si sigue por encima del límite; si ya no lo excede, se re-publica al instante.
        if (
            get_settings().publication_review_required
            and prop.review_status == PublicationReviewStatus.REJECTED
            and any(key not in {"status"} for key in payload)
        ):
            if self._exceeds_publish_limit(user):
                payload["review_status"] = PublicationReviewStatus.PENDING
                payload["review_note"] = None
            else:
                payload["review_status"] = PublicationReviewStatus.APPROVED
                payload["review_note"] = None
        return self.repo.update(prop, payload=payload)

    def delete(self, user: User, property_id: int) -> None:
        prop = self._get_or_404(property_id)
        if not user.is_staff:
            self._ensure_owner(user, prop)
        self._delete_property_atomic(prop)

    def _delete_property_atomic(self, prop: Property) -> None:
        """Borra la publicación en UNA sola transacción.

        - Conserva el historial de pagos desvinculándolos (`property_id = NULL`).
        - Borra hijos explícitamente en orden FK para no depender de cascadas ni de
          `PRAGMA foreign_keys`.
        - Los archivos de storage se borran DESPUÉS del commit (best-effort): nunca
          quedan avisos sin fotos por un fallo a mitad de camino.
        """
        prop_id = prop.id
        image_urls = [img.url for img in prop.images]
        try:
            prop_ids = select(Property.id).where(Property.id == prop_id)
            inquiry_ids = select(Inquiry.id).where(Inquiry.property_id.in_(prop_ids))
            self.db.execute(
                delete(InquiryReply)
                .where(InquiryReply.inquiry_id.in_(inquiry_ids))
                .execution_options(synchronize_session=False)
            )
            self.db.execute(
                delete(Inquiry)
                .where(Inquiry.property_id.in_(prop_ids))
                .execution_options(synchronize_session=False)
            )
            self.db.execute(
                delete(Report)
                .where(Report.property_id.in_(prop_ids))
                .execution_options(synchronize_session=False)
            )
            self.db.execute(
                update(Payment)
                .where(Payment.property_id.in_(prop_ids))
                .values(property_id=None)
                .execution_options(synchronize_session=False)
            )
            self.db.execute(
                delete(PropertyImage)
                .where(PropertyImage.property_id.in_(prop_ids))
                .execution_options(synchronize_session=False)
            )
            self.db.expire_all()
            self.db.execute(
                delete(Property)
                .where(Property.id == prop_id)
                .execution_options(synchronize_session=False)
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        for url in image_urls:
            try:
                self.storage.delete(url)
            except Exception as exc:  # noqa: BLE001 - limpieza best-effort post-commit
                logger.warning("No se pudo borrar imagen %s tras commit: %s", url, exc)
        self._cleanup_dir(prop_id)

    def mine(self, user: User) -> list[Property]:
        return self.repo.by_owner(user.id)

    @staticmethod
    def _cleanup_dir(property_id: int) -> None:
        try:
            StorageService().delete_property_dir(property_id)
        except Exception as exc:  # noqa: BLE001 - limpieza best-effort
            logger.warning("No se pudo limpiar el directorio de la propiedad %s: %s", property_id, exc)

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
        # Publicar es gratis: rechazar no devuelve créditos ni toca pagos históricos.
        # El dueño puede corregir y reenviar sin costo.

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
        settings = get_settings()

        # Conteo fresco en BD (no depende de la colección cacheada en la sesión).
        existing_count = self.db.execute(
            select(func.count()).select_from(PropertyImage).where(PropertyImage.property_id == prop.id)
        ).scalar_one()
        if existing_count >= settings.max_images_per_property:
            raise BadRequestError(
                f"Cada publicación admite hasta {settings.max_images_per_property} fotos. "
                "Eliminá alguna para subir otra."
            )

        # Una sola lectura acotada en memoria (máx. max_upload_mb + 1 bytes).
        content = self.storage.read_bounded(file)
        digest = hashlib.sha256(content).hexdigest()
        duplicated = self.db.execute(
            select(PropertyImage.id)
            .join(Property, Property.id == PropertyImage.property_id)
            .where(
                PropertyImage.sha256 == digest,
                Property.id != prop.id,
                Property.review_status != PublicationReviewStatus.REJECTED,
            )
        ).first()
        if duplicated is not None:
            raise ConflictError(
                "Esta foto ya aparece en otra publicación. Usá imágenes propias del inmueble."
            )
        url = self.storage.save(file, property_id, content=content)
        image = PropertyImage(
            property_id=prop.id,
            url=url,
            sha256=digest,
            orden=existing_count,
            is_primary=existing_count == 0,
        )
        try:
            self.db.add(image)
            self.db.commit()
            self.db.refresh(image)
        except Exception:
            self.db.rollback()
            # No dejar objetos huérfanos ocupando el bucket de Supabase si falló el commit.
            self.storage.delete(url)
            raise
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
        except Exception as exc:  # noqa: BLE001 - limpieza best-effort post-commit
            logger.warning("No se pudo eliminar el archivo de imagen %s: %s", url, exc)