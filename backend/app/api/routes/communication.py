from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.ratelimit import rate_allow
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import RateLimitError
from app.models import Inquiry, User
from app.schemas.communication import (
    InquiryCreate,
    InquiryOut,
    InquiryOwnerOut,
    InquiryReplyCreate,
    ReportCreate,
    ReportOut,
)
from app.schemas.property import Paginated
from app.services.communication_service import CommunicationService

router = APIRouter(tags=["communication"])


def _inquiry_out(inquiry: Inquiry) -> InquiryOut:
    image = next((img for img in inquiry.property.images if img.is_primary), None)
    owner = inquiry.property.owner
    # La cuenta institucional publica por terceros: su email y teléfono personales
    # no se exponen en los listados de consultas (igual que en `contact` del aviso).
    institutional = owner.email.strip().lower() == get_settings().institutional_email_normalized
    return InquiryOut(
        id=inquiry.id,
        property_id=inquiry.property_id,
        property_title=inquiry.property.title,
        property_image=image.url if image else None,
        sender_id=inquiry.sender_id,
        sender=inquiry.sender,
        message=inquiry.message,
        replies=inquiry.replies,
        is_read=inquiry.is_read,
        created_at=inquiry.created_at,
        recipient_email=None if institutional else owner.email,
        recipient_phone=None if institutional else owner.phone,
        recipient_first_name=owner.first_name,
        recipient_last_name=owner.last_name,
    )


def _inquiry_owner_out(inquiry: Inquiry) -> InquiryOwnerOut:
    out = _inquiry_out(inquiry).model_dump()
    institutional_sender = (
        inquiry.sender.email.strip().lower() == get_settings().institutional_email_normalized
    )
    return InquiryOwnerOut(
        **out,
        sender_email=None if institutional_sender else inquiry.sender.email,
        sender_phone=None if institutional_sender else inquiry.sender.phone,
    )


def _paginated(items, total, page, limit) -> Paginated:
    return Paginated(
        items=items,
        total=total,
        page=page,
        limit=limit,
        total_pages=(total + limit - 1) // limit if total else 0,
    )


@router.post("/inquiries", response_model=InquiryOut, status_code=status.HTTP_201_CREATED, summary="Enviar consulta al dueño")
def create_inquiry(
    data: InquiryCreate,
    background_tasks: BackgroundTasks,
    request: Request,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InquiryOut:
    settings = get_settings()
    if settings.rate_limit_enabled:
        ip = request.client.host if request.client else "unknown"
        if not rate_allow(f"inquiry:create:{ip}", 20):
            raise RateLimitError("Estás enviando consultas muy rápido. Esperá un minuto y volvé a intentar.")
        if not rate_allow(f"inquiry:create:user:{current.id}", 10):
            raise RateLimitError("Llegaste al límite de consultas por minuto. Esperá un momento y volvé a intentar.")
    inquiry = CommunicationService(db).create_inquiry(current, data, background_tasks)
    return _inquiry_out(inquiry)


@router.get("/inquiries/inbox", response_model=Paginated[InquiryOwnerOut], summary="Consultas recibidas (dueño)")
def inquiry_inbox(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Paginated[InquiryOwnerOut]:
    items, total = CommunicationService(db).inbox(current, page, limit)
    return _paginated([_inquiry_owner_out(i) for i in items], total, page, limit)


@router.get("/inquiries/sent", response_model=Paginated[InquiryOut], summary="Consultas que envié")
def inquiry_sent(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=50),
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Paginated[InquiryOut]:
    items, total = CommunicationService(db).sent(current, page, limit)
    return _paginated([_inquiry_out(i) for i in items], total, page, limit)


@router.get("/inquiries/unread-count", summary="Cantidad de consultas sin leer (dueño)")
def inquiry_unread_count(
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return {"count": CommunicationService(db).unread_count(current)}


@router.get("/inquiries/{inquiry_id}", response_model=InquiryOwnerOut, summary="Conversación de una consulta (participantes)")
def inquiry_detail(
    inquiry_id: int,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InquiryOwnerOut:
    inquiry = CommunicationService(db).get_thread(current, inquiry_id)
    return _inquiry_owner_out(inquiry)


@router.post(
    "/inquiries/{inquiry_id}/replies",
    response_model=InquiryOwnerOut,
    status_code=status.HTTP_201_CREATED,
    summary="Responder dentro de una consulta (solo participantes)",
)
def create_inquiry_reply(
    inquiry_id: int,
    data: InquiryReplyCreate,
    background_tasks: BackgroundTasks,
    request: Request,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InquiryOwnerOut:
    settings = get_settings()
    if settings.rate_limit_enabled:
        ip = request.client.host if request.client else "unknown"
        if not rate_allow(f"inquiry:reply:{ip}", 30):
            raise RateLimitError("Estás respondiendo muy rápido. Esperá un minuto y volvé a intentar.")
        if not rate_allow(f"inquiry:reply:user:{current.id}", 20):
            raise RateLimitError("Llegaste al límite de respuestas por minuto. Esperá un momento y volvé a intentar.")
    inquiry = CommunicationService(db).create_reply(current, inquiry_id, data, background_tasks)
    return _inquiry_owner_out(inquiry)


@router.patch("/inquiries/{inquiry_id}/read", response_model=InquiryOwnerOut, summary="Marcar consulta como leída")
def mark_inquiry_read(
    inquiry_id: int,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InquiryOwnerOut:
    inquiry = CommunicationService(db).mark_read(current, inquiry_id)
    return _inquiry_owner_out(inquiry)


@router.post("/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED, summary="Reportar publicación")
def create_report(
    data: ReportCreate,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReportOut:
    return CommunicationService(db).create_report(current, data)