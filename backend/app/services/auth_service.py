import html as html_lib

from fastapi import BackgroundTasks
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, PermissionDeniedError
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    decode_access_token,
    hash_password,
    password_fingerprint,
    verify_password_constant_time,
)
from app.models import User
from app.models.enums import UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.auth import UserLogin, UserRegister
from app.services.email_service import send_email


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = UserRepository(db)

    def register(self, data: UserRegister) -> User:
        if data.role == UserRole.OWNER and (not data.phone or not data.phone.strip()):
            raise BadRequestError("El teléfono es obligatorio para registrarte como dueño directo.")
        if data.role == UserRole.OWNER and not data.declaration_titular:
            raise BadRequestError(
                "Para registrarte como Dueño Directo debés declarar que sos titular o poseedor directo del inmueble "
                "(no intermediario inmobiliario)."
            )
        if data.role == UserRole.OWNER and not data.has_title_or_authorization:
            raise BadRequestError(
                "Para publicar necesitás poseer el título de propiedad o una autorización "
                "para ofrecer el inmueble."
            )
        # Los números de inmobiliarias locales quedan fuera de la plataforma.
        settings = get_settings()
        forbidden = settings.blocked_phone_numbers_set
        from app.core.phones import normalize_phone

        phone_norm = normalize_phone(data.phone)
        whatsapp_norm = normalize_phone(data.whatsapp)
        if (phone_norm and phone_norm in forbidden) or (whatsapp_norm and whatsapp_norm in forbidden):
            raise BadRequestError(
                "Ese número pertenece a una inmobiliaria. LibreInmuebles es solo para dueños directos."
            )
        if self.repo.get_by_email(data.email) is not None:
            raise ConflictError("Ya existe un usuario con ese email.")
        try:
            return self.repo.create(
                email=data.email,
                password_hash=hash_password(data.password),
                first_name=data.first_name,
                last_name=data.last_name,
                role=data.role,
                declaration_titular=bool(data.declaration_titular),
                has_title_or_authorization=(
                    bool(data.has_title_or_authorization) if data.role == UserRole.OWNER else False
                ),
                is_staff=data.email in settings.staff_emails_list,
                phone=data.phone,
                whatsapp=data.whatsapp,
            )
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Ya existe un usuario con ese email.")

    def become_owner(self, user: User, declaration_titular: bool, has_title_or_authorization: bool) -> User:
        """Habilita el perfil de Dueño Directo a una cuenta ya creada (ej. buscador).

        No cambia el rol de staff: un moderador conserva sus permisos y además puede publicar.
        """
        if not declaration_titular:
            raise BadRequestError(
                "Para publicar tenés que declarar que sos titular o poseedor directo del inmueble."
            )
        if not has_title_or_authorization:
            raise BadRequestError(
                "Sin título de propiedad o autorización para ofrecer el inmueble no podés publicar."
            )
        user.role = UserRole.OWNER
        user.declaration_titular = True
        user.has_title_or_authorization = True
        self.db.commit()
        self.db.refresh(user)
        return user

    def login(self, data: UserLogin) -> str:
        user = self.repo.get_by_email(data.email)
        # Siempre corre bcrypt (contra un hash dummy si el email no existe)
        # para no revelar qué emails están registrados por diferencia de tiempo.
        if not verify_password_constant_time(data.password, user.password_hash if user else None):
            self._fail()
        if not user.is_active:
            raise PermissionDeniedError("Tu cuenta está desactivada.")
        return create_access_token(
            str(user.id), user.role.value, password_fingerprint(user.password_hash)
        )

    def request_password_reset(self, email: str, background_tasks: BackgroundTasks | None = None) -> None:
        """Envía el enlace de recuperación. No revela si el email existe (anti-enumeración).

        El envío HTTP/SMTP va a `background_tasks` para no bloquear la respuesta
        hasta 10 segundos (Render Free tiene CPU limitada).
        """
        user = self.repo.get_by_email(email)
        if user is None or not user.is_active:
            return
        # Capturamos escalares ahora (la Session se cierra antes de la background task).
        to_email = user.email
        first_name = user.first_name
        token = create_password_reset_token(user.id)
        site = get_settings().frontend_url.rstrip("/")
        url = f"{site}/restablecer-clave?token={token}"
        text = (
            f"Hola {first_name},\n\n"
            "Recibimos una solicitud para restablecer tu contraseña.\n"
            f"Entrá a este enlace (válido por 15 minutos): {url}\n\n"
            "Si no pediste esto, ignorá este correo.\n"
            "— LibreInmuebles"
        )
        html = (
            "<p>Hola <strong>{}</strong>,</p>"
            "<p>Recibimos una solicitud para restablecer tu contraseña.</p>"
            '<p><a href="{}">Restablecer contraseña</a> (enlace válido por 15 minutos).</p>'
            "<p>Si no pediste esto, ignorá este correo.</p>"
            "<p>— LibreInmuebles</p>"
        ).format(html_lib.escape(first_name), html_lib.escape(url, quote=True))
        subject = "Restablecé tu contraseña en LibreInmuebles"
        if background_tasks is not None:
            background_tasks.add_task(send_email, to=to_email, subject=subject, text=text, html=html)
        else:
            send_email(to=to_email, subject=subject, text=text, html=html)

    def reset_password(self, token: str, new_password: str) -> User:
        try:
            payload = decode_access_token(token, expected_type="password_reset")
            user_id = int(payload.get("sub"))
        except (PermissionDeniedError, TypeError, ValueError):
            raise BadRequestError("El enlace no es válido o ya caducó. Pedí uno nuevo.")
        user = self.repo.get_by_id(user_id)
        if user is None or not user.is_active:
            raise BadRequestError("El enlace no es válido o ya caducó. Pedí uno nuevo.")
        user.password_hash = hash_password(new_password)
        self.db.commit()
        self.db.refresh(user)
        return user

    @staticmethod
    def _fail() -> None:
        raise PermissionDeniedError("Email o contraseña incorrectos.")