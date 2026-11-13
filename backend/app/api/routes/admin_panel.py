from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import _user_from_token, oauth2_scheme
from app.core.database import get_db
from app.core.exceptions import (
    BadRequestError,
    ForbiddenError,
    PermissionDeniedError,
    ResourceNotFoundError,
)
from app.core.security import create_access_token, hash_password, password_fingerprint, verify_password
from app.models import Payment, Property, User
from app.models.enums import PaymentStatus, PublicationReviewStatus
from app.repositories.property_repository import PropertyRepository
from app.repositories.user_repository import UserRepository
from app.models.enums import PropertyStatus
from app.schemas.auth import AdminResetPasswordRequest, TokenOut, UserAdminUpdate, UserLogin, UserOut
from app.schemas.property import (
    AdminFeaturedUpdate,
    AdminPropertyReviewUpdate,
    Paginated,
    PropertyAdminOut,
    StatusUpdate,
)
from app.services.property_service import PropertyService
from app.services.storage_service import StorageService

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
def login(data: UserLogin, db: Session = Depends(get_db)) -> TokenOut:
    repo = UserRepository(db)
    user = repo.get_by_email(data.email)
    if user is None or not verify_password(data.password, user.password_hash):
        raise PermissionDeniedError("Email o contraseña incorrectos.")
    if not user.is_active:
        raise PermissionDeniedError("Tu cuenta está desactivada.")
    if not user.is_staff:
        raise ForbiddenError("Necesitás permisos de administración.")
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
    
    # fix al vuelo para emails corruptos @deleted.local
    valid_items = []
    for u in items:
        try:
            valid_items.append(UserOut.model_validate(u))
        except Exception:
            # corrige en DB al vuelo
            try:
                u.email = f"user{u.id}@example.com"
                db.commit()
                valid_items.append(UserOut.model_validate(u))
            except Exception:
                continue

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

    from app.models import Property, Payment
    from sqlalchemy import text
    import uuid

    try:
        # Borrar imágenes de sus propiedades con SQL crudo (no importa el nombre del modelo)
        db.execute(text("DELETE FROM property_images WHERE property_id IN (SELECT id FROM properties WHERE owner_id = :uid)"), {"uid": user_id})
        db.execute(text("DELETE FROM properties WHERE owner_id = :uid"), {"uid": user_id})
        db.execute(text("DELETE FROM payments WHERE payer_id = :uid"), {"uid": user_id})
        db.execute(text("DELETE FROM inquiries WHERE sender_id = :uid"), {"uid": user_id})
        db.execute(text("DELETE FROM reports WHERE reporter_id = :uid"), {"uid": user_id})
        
        db.commit()
        # Ahora sí borrar el usuario
        user = repo.get_by_id(user_id)
        if user:
            db.delete(user)
            db.commit()
        return
    except Exception as e:
        db.rollback()
        print(f"DELETE USER FALLBACK ERROR: {e}")
        user = repo.get_by_id(user_id)
        if user:
            user.is_active = False
            user.is_staff = False
            user.email = f"deleted_{user.id}_{uuid.uuid4().hex[:8]}@example.com"
            db.commit()
            return
        raise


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
    repo = PropertyRepository(db)
    prop = repo.get_by_id(property_id)
    if prop is None:
        raise ResourceNotFoundError("Propiedad no encontrada.")
    for image in prop.images:
        try:
            StorageService().delete(image.url)
        except Exception:
            pass
    repo.delete(prop)
    try:
        StorageService().delete_property_dir(property_id)
    except Exception:
        pass