from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.database import get_db
from app.models import Payment, Property, Report, User
from app.models.enums import PaymentStatus, PropertyStatus, PublicationReviewStatus, ReportStatus
from app.schemas.property import (
    FeaturedUpdate,
    Paginated,
    PropertyAdminOut,
    PublicationReviewUpdate,
)
from app.services.property_service import PropertyService

router = APIRouter(prefix="/admin", tags=["admin"])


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


@router.get("/overview", summary="Resumen para el panel de administración")
def overview(
    _: User = Depends(get_current_staff),
    db: Session = Depends(get_db),
) -> dict:
    now = datetime.now(timezone.utc)
    return {
        "pending_publications": db.execute(
            select(func.count(Property.id)).where(
                Property.review_status == PublicationReviewStatus.PENDING
            )
        ).scalar_one(),
        "pending_payments": db.execute(
            select(func.count(Payment.id)).where(Payment.status == PaymentStatus.PENDING)
        ).scalar_one(),
        "pending_reports": db.execute(
            select(func.count(Report.id)).where(Report.status == ReportStatus.PENDING)
        ).scalar_one(),
        "featured_active": db.execute(
            select(func.count(Property.id)).where(
                Property.featured_until.is_not(None), Property.featured_until > now
            )
        ).scalar_one(),
        "total_publications": db.execute(select(func.count(Property.id))).scalar_one(),
        "total_users": db.execute(select(func.count(User.id))).scalar_one(),
    }


@router.get(
    "/properties",
    response_model=Paginated[PropertyAdminOut],
    summary="Publicaciones para administración (staff)",
)
def list_properties(
    review_status: PublicationReviewStatus | None = None,
    status: PropertyStatus | None = None,
    featured_only: bool = False,
    q: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    _: User = Depends(get_current_staff),
    db: Session = Depends(get_db),
) -> Paginated[PropertyAdminOut]:
    items, total = PropertyService(db).admin_list(
        review_status, status, featured_only, q, page, limit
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
    summary="Aprobar o rechazar una publicación (staff)",
)
def review_property(
    property_id: int,
    data: PublicationReviewUpdate,
    staff: User = Depends(get_current_staff),
    db: Session = Depends(get_db),
) -> PropertyAdminOut:
    prop = PropertyService(db).review(property_id, staff, data.approve, data.note)
    return _admin_out(prop)


@router.patch(
    "/properties/{property_id}/featured",
    response_model=PropertyAdminOut,
    summary="Destacar o quitar el destacado de una publicación (staff)",
)
def set_featured(
    property_id: int,
    data: FeaturedUpdate,
    staff: User = Depends(get_current_staff),
    db: Session = Depends(get_db),
) -> PropertyAdminOut:
    prop = PropertyService(db).set_featured(property_id, staff, data.featured, data.days)
    return _admin_out(prop)
