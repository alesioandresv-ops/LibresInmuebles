import html as html_lib

from fastapi import BackgroundTasks
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, ResourceNotFoundError
from app.models import Inquiry, Property, User
from app.models.enums import PropertyStatus
from app.repositories.inquiry_repository import InquiryRepository
from app.repositories.report_repository import ReportRepository
from app.schemas.communication import InquiryCreate, InquiryReplyCreate, ReportCreate
from app.services.email_service import send_email


def _deliver_email(
    background_tasks: BackgroundTasks | None,
    *,
    to: str,
    subject: str,
    text: str,
    html: str,
) -> None:
    if background_tasks is not None:
        background_tasks.add_task(send_email, to=to, subject=subject, text=text, html=html)
    else:
        send_email(to=to, subject=subject, text=text, html=html)


class CommunicationService:
    def __init__(self, db: Session):
        self.db = db
        self.inquiries = InquiryRepository(db)
        self.reports = ReportRepository(db)

    def create_inquiry(
        self,
        user: User,
        data: InquiryCreate,
        background_tasks: BackgroundTasks | None = None,
    ):
        prop = self.db.get(Property, data.property_id)
        if prop is None:
            raise ResourceNotFoundError("Propiedad no encontrada.")
        if prop.status in (
            PropertyStatus.FINISHED,
            PropertyStatus.SOLD,
            PropertyStatus.RENTED,
        ):
            raise BadRequestError(
                "Esta publicación ya no está activa, no se pueden enviar consultas."
            )
        if prop.owner_id == user.id:
            raise BadRequestError("No podés consultar sobre tu propia publicación.")
        inquiry = self.inquiries.create(user.id, data.property_id, data.message)
        self._notify_owner(prop, user, data.message, background_tasks)
        return inquiry

    @staticmethod
    def _notify_owner(
        prop: Property,
        sender: User,
        message: str,
        background_tasks: BackgroundTasks | None = None,
    ) -> None:
        # Escalares copiados antes de que cierre la sesión.
        to_email = prop.owner.email
        owner_first = prop.owner.first_name or ""
        title = prop.title
        sender_email = sender.email
        sender_name = f"{sender.first_name} {sender.last_name}".strip()

        site = get_settings().frontend_url.rstrip("/")
        link = f"{site}/mensajes"
        reply_email = f"mailto:{to_email}?subject=Re:%20{title}"
        text = (
            f"Hola {owner_first},\n\n"
            f"{sender_name} ({sender_email}) te escribió por tu publicación «{title}»:\n\n"
            f"«{message}»\n\n"
            f"Respondé desde tu bandeja de mensajes: {link}\n"
            f"O por email: {reply_email}\n\n"
            "— LibreInmuebles"
        )
        html = (
            "<p>Hola <strong>{}</strong>,</p>"
            "<p><strong>{}</strong> ({}) te escribió por tu publicación «{}»:</p>"
            "<blockquote>{}</blockquote>"
            '<p><a href="{}">Abrir mensajes</a></p>'
            "<p>— LibreInmuebles</p>"
        ).format(
            html_lib.escape(owner_first),
            html_lib.escape(sender_name),
            html_lib.escape(sender_email),
            html_lib.escape(title),
            html_lib.escape(message).replace("\n", "<br>"),
            html_lib.escape(link, quote=True),
        )
        _deliver_email(
            background_tasks,
            to=to_email,
            subject=f"Nueva consulta sobre «{title}»",
            text=text,
            html=html,
        )

    def inbox(self, user: User, page: int, limit: int):
        return self.inquiries.inbox(user.id, page, limit)

    def sent(self, user: User, page: int, limit: int):
        return self.inquiries.sent(user.id, page, limit)

    def unread_count(self, user: User) -> int:
        return self.inquiries.unread_count(user.id)

    def mark_read(self, user: User, inquiry_id: int):
        inquiry = self.inquiries.get(inquiry_id)
        if inquiry is None:
            raise ResourceNotFoundError("Consulta no encontrada.")
        prop = self.db.get(Property, inquiry.property_id)
        if prop is None or prop.owner_id != user.id:
            raise ForbiddenError("No tenés permisos sobre esta consulta.")
        return self.inquiries.mark_as_read(inquiry)

    @staticmethod
    def _ensure_participant(user: User, inquiry: Inquiry, prop: Property) -> None:
        if inquiry.sender_id != user.id and prop.owner_id != user.id:
            raise ForbiddenError("No tenés permisos sobre esta conversación.")

    def get_thread(self, user: User, inquiry_id: int):
        inquiry = self.inquiries.get_with_details(inquiry_id)
        if inquiry is None:
            raise ResourceNotFoundError("Consulta no encontrada.")
        prop = self.db.get(Property, inquiry.property_id)
        if prop is None:
            raise ResourceNotFoundError("Propiedad no encontrada.")
        self._ensure_participant(user, inquiry, prop)
        return inquiry

    def create_reply(
        self,
        user: User,
        inquiry_id: int,
        data: InquiryReplyCreate,
        background_tasks: BackgroundTasks | None = None,
    ):
        inquiry = self.inquiries.get_with_details(inquiry_id)
        if inquiry is None:
            raise ResourceNotFoundError("Consulta no encontrada.")
        prop = self.db.get(Property, inquiry.property_id)
        if prop is None:
            raise ResourceNotFoundError("Propiedad no encontrada.")
        self._ensure_participant(user, inquiry, prop)
        if inquiry.sender_id == user.id and prop.owner_id == user.id:
            raise ForbiddenError("No podés responderte a vos mismo.")
        self.inquiries.add_reply(inquiry.id, user.id, data.message)
        self._notify_reply(inquiry, prop, user, data.message, background_tasks)
        return self.inquiries.get_with_details(inquiry_id)

    @staticmethod
    def _notify_reply(
        inquiry: Inquiry,
        prop: Property,
        replier: User,
        message: str,
        background_tasks: BackgroundTasks | None = None,
    ) -> None:
        settings = get_settings()
        site = settings.frontend_url.rstrip("/")
        link = f"{site}/mensajes"
        replier_name = f"{replier.first_name} {replier.last_name}".strip()
        is_owner = replier.id == prop.owner_id
        recipient = inquiry.sender if is_owner else prop.owner
        # Escalares antes de que cierre la sesión.
        to_email = recipient.email
        recipient_first = recipient.first_name or ""
        title = prop.title

        text = (
            f"Hola {recipient_first},\n\n"
            f"{replier_name} respondió en la conversación sobre «{title}»:\n\n"
            f"«{message}»\n\n"
            f"Abrí la conversación: {link}\n\n"
            "— LibreInmuebles"
        )
        html = (
            "<p>Hola <strong>{}</strong>,</p>"
            "<p><strong>{}</strong> respondió en la conversación sobre «{}»:</p>"
            "<blockquote>{}</blockquote>"
            '<p><a href="{}">Abrir conversación</a></p>'
            "<p>— LibreInmuebles</p>"
        ).format(
            html_lib.escape(recipient_first),
            html_lib.escape(replier_name),
            html_lib.escape(title),
            html_lib.escape(message).replace("\n", "<br>"),
            html_lib.escape(link, quote=True),
        )
        _deliver_email(
            background_tasks,
            to=to_email,
            subject=f"Respuesta sobre «{title}»",
            text=text,
            html=html,
        )

    def create_report(self, user: User, data: ReportCreate):
        prop = self.db.get(Property, data.property_id)
        if prop is None:
            raise ResourceNotFoundError("Propiedad no encontrada.")
        if prop.owner_id == user.id:
            raise ForbiddenError("No podés reportar tu propia publicación.")
        if self.reports.exists_same(user.id, data.property_id):
            raise ConflictError("Ya reportaste esta publicación.")
        try:
            return self.reports.create(user.id, data.property_id, data.reason, data.details)
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Ya reportaste esta publicación.")
