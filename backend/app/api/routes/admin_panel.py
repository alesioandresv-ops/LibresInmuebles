import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request
from pydantic import ValidationError
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.api.deps import _user_from_token, oauth2_scheme
from app.api.ratelimit import rate_allow
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import (
    BadRequestError,
    ForbiddenError,
    PermissionDeniedError,
    RateLimitError,
    ResourceNotFoundError,
)
from app.core.security import (
    create_access_token,
    hash_password,
    password_fingerprint,
    verify_password_constant_time,
)
from app.models import (
    Inquiry,
    InquiryReply,
    Payment,
    Property,
    PropertyImage,
    Report,
    User,
)
from app.models.enums import PaymentStatus, PropertyStatus, PublicationReviewStatus
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    AdminResetPasswordRequest,
    TokenOut,
    UserAdminUpdate,
    UserLogin,
    UserOut,
)
from app.schemas.property import (
    AdminFeaturedUpdate,
    AdminPropertyReviewUpdate,
    Paginated,
    PropertyAdminOut,
    StatusUpdate,
)
from app.services.property_service import PropertyService
from app.services.storage_service import StorageService

logger = logging.getLogger("libreinmuebles")

router = APIRouter(prefix="/api/admin", tags=["admin-panel"])


def get_current_staff_user(
    token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    if token is None:
        raise PermissionDeniedError("No autenticado.")
    user = _user_from_token(token, db)
    if user is None or not user.is_active:
        raise PermissionDeniedError("Usuario inválido o desactivado.")
    if not user.is_staff:
        raise ForbiddenError("Necesitás permisos de administración.")
    return user


def _is_institutional(user: User) -> bool:
    return user.email.strip().lower() == get_settings().institutional_email_normalized


def _admin_out(prop: Property) -> PropertyAdminOut:
    primary = next((img for img in prop.images if img.is_primary), None)
    return PropertyAdminOut(
        id=prop.id,
        title=prop.title,
        description=prop.description,
        operation_type=prop.operation_type,
        property_type=prop.property_type,
        status=prop.status,
        review_status=prop.review_status,
        review_note=prop.review_note,
        publication_paid=prop.publication_paid,
        featured_until=prop.featured_until,
        price=prop.price,
        currency=prop.currency,
        neighborhood=prop.neighborhood,
        address=prop.address,
        bedrooms=prop.bedrooms,
        bathrooms=prop.bathrooms,
        surface_m2=prop.surface_m2,
        owner_id=prop.owner_id,
        owner_name=prop.owner_name or f"{prop.owner.first_name} {prop.owner.last_name}",
        owner_email=prop.owner.email,
        primary_image_url=primary.url if primary else None,
        created_at=prop.created_at,
    )


@router.post("/login", response_model=TokenOut, summary="Login del panel de administración")
def login(data: UserLogin, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    settings = get_settings()
    ip = request.client.host if request.client else "desconocido"
    if settings.rate_limit_enabled:
        if not rate_allow(f"admin-login:{ip}", settings.rate_limit_admin_login_per_minute):
            raise RateLimitError()
        if not rate_allow(
            f"admin-login:{ip}:{data.email}",
            max(1, settings.rate_limit_admin_login_per_minute // 2),
        ):
            raise RateLimitError()

    repo = UserRepository(db)
    user = repo.get_by_email(data.email)
    # Mensaje único para email inexistente, password incorrecta o cuenta sin rol staff:
    # evita enumerar qué cuentas son administradoras.
    password_ok = verify_password_constant_time(
        data.password, user.password_hash if user is not None else None
    )
    if user is None or not password_ok or not user.is_staff:
        raise PermissionDeniedError("Email o contraseña incorrectos.")
    if not user.is_active:
        raise PermissionDeniedError("Tu cuenta está desactivada.")
    token = create_access_token(
        str(user.id), user.role.value, password_fingerprint(user.password_hash), is_staff=True
    )
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.get("/stats", summary="Estadísticas del panel de administración")
def stats(
    staff: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db),
) -> dict:
    now = datetime.now(timezone.utc)
    return {
        "total_users": db.query(User).count(),
        "total_properties": db.query(Property).count(),
        "pending_properties": db.query(Property)
        .filter(Property.review_status == PublicationReviewStatus.PENDING)
        .count(),
        "featured_count": db.query(Property)
        .filter(Property.featured_until.is_not(None), Property.featured_until > now)
        .count(),
        "pending_payments": db.query(Payment)
        .filter(Payment.status == PaymentStatus.PENDING)
        .count(),
    }


@router.get("/users", response_model=Paginated[UserOut], summary="Listar usuarios (admin)")
def list_users(
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    is_staff: bool | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    staff: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db),
) -> Paginated[UserOut]:
    items, total = UserRepository(db).list_users(search, is_staff, is_active, page, limit)

    # Serialización pura de solo lectura: un GET jamás hace UPDATE/COMMIT en la BD.
    # Si un registro histórico tiene un email que ya no pasa EmailStr, se muestra
    # un placeholder en la respuesta sin mutar el objeto ORM.
    valid_items: list[UserOut] = []
    for u in items:
        try:
            valid_items.append(UserOut.model_validate(u))
        except ValidationError:
            data = {col.name: getattr(u, col.name) for col in u.__table__.columns}
            data["email"] = f"usuario-{u.id}@example.com"
            try:
                valid_items.append(UserOut.model_validate(data))
            except ValidationError:
                logger.warning("No se pudo serializar usuario id=%s en list_users", u.id)

    return Paginated(
        items=valid_items,
        total=total,
        page=page,
        limit=limit,
        total_pages=(total + limit - 1) // limit if total else 0,
    )


@router.patch("/users/{user_id}", response_model=UserOut, summary="Actualizar usuario (admin)")
def update_user(
    user_id: int,
    data: UserAdminUpdate,
    staff: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db),
) -> UserOut:
    repo = UserRepository(db)
    user = repo.get_by_id(user_id)
    if user is None:
        raise ResourceNotFoundError("Usuario no encontrado.")

    deactivating = data.is_active is False
    removing_staff = data.is_staff is False

    if user.id == staff.id and (deactivating or removing_staff):
        raise BadRequestError(
            "No podés desactivar tu propia cuenta ni quitarte el rol de administrador."
        )
    if _is_institutional(user) and (deactivating or removing_staff):
        raise BadRequestError("No se puede desactivar ni quitar permisos a la cuenta institucional.")
    if user.is_staff and user.id != staff.id and (deactivating or removing_staff):
        raise ForbiddenError("No podés desactivar ni quitar el rol a otro administrador.")

    if data.is_active is not None:
        user.is_active = data.is_active
    if data.is_staff is not None:
        user.is_staff = data.is_staff
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.delete("/users/{user_id}", status_code=204, summary="Borrar usuario (admin)")
def delete_user(
    user_id: int,
    staff: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db),
) -> None:
    if user_id == staff.id:
        raise BadRequestError("No podés borrarte a vos mismo.")
    repo = UserRepository(db)
    user = repo.get_by_id(user_id)
    if user is None:
        raise ResourceNotFoundError("Usuario no encontrado.")
    if user.is_staff:
        raise ForbiddenError("No se pueden borrar cuentas de administradores.")
    if _is_institutional(user):
        raise ForbiddenError("La cuenta institucional no se puede borrar.")

    # Subconsultas sobre propiedades e hilos del usuario (incluye hilos que el usuario
    # inició en propiedades de terceros, cuyas respuestas de terceros también caen).
    user_props = select(Property.id).where(Property.owner_id == user_id)
    doomed_inquiries = select(Inquiry.id).where(
        (Inquiry.sender_id == user_id) | (Inquiry.property_id.in_(user_props))
    )

    image_urls = list(
        db.scalars(select(PropertyImage.url).where(PropertyImage.property_id.in_(user_props))).all()
    )

    # UNA sola transacción, en orden seguro para todas las FKs, sin fallback destructivo
    # ni renombrado de emails. Si algo falla se hace rollback completo y se propaga el error.
    try:
        db.execute(
            delete(InquiryReply)
            .where(
                (InquiryReply.sender_id == user_id)
                | (InquiryReply.inquiry_id.in_(doomed_inquiries))
            )
            .execution_options(synchronize_session=False)
        )
        db.execute(
            delete(Inquiry)
            .where(
                (Inquiry.sender_id == user_id) | (Inquiry.property_id.in_(user_props))
            )
            .execution_options(synchronize_session=False)
        )
        db.execute(
            delete(Report)
            .where(
                (Report.reporter_id == user_id) | (Report.property_id.in_(user_props))
            )
            .execution_options(synchronize_session=False)
        )
        db.execute(
            update(Payment)
            .where(Payment.reviewed_by_id == user_id)
            .values(reviewed_by_id=None)
            .execution_options(synchronize_session=False)
        )
        db.execute(
            update(Payment)
            .where(Payment.property_id.in_(user_props))
            .values(property_id=None)
            .execution_options(synchronize_session=False)
        )
        db.execute(
            delete(Payment)
            .where(Payment.payer_id == user_id)
            .execution_options(synchronize_session=False)
        )
        db.execute(
            delete(PropertyImage)
            .where(PropertyImage.property_id.in_(user_props))
            .execution_options(synchronize_session=False)
        )
        db.execute(
            delete(Property)
            .where(Property.owner_id == user_id)
            .execution_options(synchronize_session=False)
        )
        db.execute(
            delete(User)
            .where(User.id == user_id)
            .execution_options(synchronize_session=False)
        )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Falló el borrado transaccional del usuario id=%s", user_id)
        raise

    # Limpieza de archivos DESPUÉS del commit (best-effort, logueada).
    storage = StorageService()
    for url in image_urls:
        try:
            storage.delete(url)
        except Exception as exc:  # noqa: BLE001
            logger.warning("No se pudo borrar imagen %s tras eliminar usuario: %s", url, exc)
    local_prop_dirs: set[int] = set()
    for url in image_urls:
        if url.startswith("/uploads/"):
            folder = url.removeprefix("/uploads/").split("/", 1)[0]
            if folder.isdigit():
                local_prop_dirs.add(int(folder))
    for pid in local_prop_dirs:
        try:
            storage.delete_property_dir(pid)
        except Exception as exc:  # noqa: BLE001
            logger.warning("No se pudo limpiar carpeta local de propiedad %s: %s", pid, exc)


@router.post(
    "/users/{user_id}/reset-password",
    response_model=UserOut,
    summary="Resetear contraseña (admin)",
)
def reset_password(
    user_id: int,
    data: AdminResetPasswordRequest,
    staff: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db),
) -> UserOut:
    repo = UserRepository(db)
    user = repo.get_by_id(user_id)
    if user is None:
        raise ResourceNotFoundError("Usuario no encontrado.")
    if user.is_staff and user.id != staff.id:
        raise ForbiddenError("No podés restablecer la contraseña de otro administrador.")
    user.password_hash = hash_password(data.new_password)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/properties", response_model=Paginated[PropertyAdminOut], summary="Listar publicaciones (admin)")
def list_properties(
    status: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    staff: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db),
) -> Paginated[PropertyAdminOut]:
    review_status = None
    featured_only = False
    if status == "pending":
        review_status = PublicationReviewStatus.PENDING
    elif status == "approved":
        review_status = PublicationReviewStatus.APPROVED
    elif status == "rejected":
        review_status = PublicationReviewStatus.REJECTED
    elif status == "featured":
        featured_only = True
    items, total = PropertyService(db).admin_list(
        review_status, None, featured_only, search, page, limit
    )
    return Paginated(
        items=[_admin_out(p) for p in items],
        total=total,
        page=page,
        limit=limit,
        total_pages=(total + limit - 1) // limit if total else 0,
    )


@router.patch(
    "/properties/{property_id}/review",
    response_model=PropertyAdminOut,
    summary="Aprobar o rechazar publicación (admin)",
)
def review_property(
    property_id: int,
    data: AdminPropertyReviewUpdate,
    staff: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db),
) -> PropertyAdminOut:
    approve: bool
    if data.approve is not None:
        approve = data.approve
    elif data.status is not None:
        approve = data.status == "approved"
    else:
        raise BadRequestError("Se requiere 'status' o 'approve'.")
    prop = PropertyService(db).review(property_id, staff, approve, data.note)
    return _admin_out(prop)


@router.patch(
    "/properties/{property_id}/status",
    response_model=PropertyAdminOut,
    summary="Cambiar estado de una propiedad (admin)",
)
def set_property_status(
    property_id: int,
    data: StatusUpdate,
    staff: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db),
) -> PropertyAdminOut:
    prop = PropertyService(db).change_status(staff, property_id, data.status)
    return _admin_out(prop)


@router.patch(
    "/properties/{property_id}/featured",
    response_model=PropertyAdminOut,
    summary="Destacar o quitar destacado (admin)",
)
def set_featured(
    property_id: int,
    data: AdminFeaturedUpdate,
    staff: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db),
) -> PropertyAdminOut:
    prop = PropertyService(db).set_featured(property_id, staff, data.is_featured, data.days)
    return _admin_out(prop)


@router.delete("/properties/{property_id}", status_code=204, summary="Borrar publicación (admin)")
def delete_property(
    property_id: int,
    staff: User = Depends(get_current_staff_user),
    db: Session = Depends(get_db),
) -> None:
    # Reutiliza el borrado transaccional único (conserva pagos, limpia storage post-commit).
    PropertyService(db).delete(staff, property_id)
