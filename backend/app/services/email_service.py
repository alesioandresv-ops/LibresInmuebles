import html as html_lib
import json
import logging
import re
import smtplib
import urllib.request
from email.message import EmailMessage

from app.core.config import get_settings

logger = logging.getLogger("libreinmuebles")

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"
_SENDER_RE = re.compile(r"^\s*(?P<name>[^<>]+?)\s*<(?P<email>[^>]+)>\s*$")


def _sender() -> tuple[str, str]:
    """Devuelve (nombre, email) desde SMTP_FROM, con un default razonable."""
    settings = get_settings()
    raw = (settings.smtp_from or "").strip()
    match = _SENDER_RE.match(raw)
    if match:
        return match.group("name").strip() or "LibreInmuebles", match.group("email").strip()
    if raw and "@" in raw:
        return "LibreInmuebles", raw
    return "LibreInmuebles", settings.smtp_user or "no-reply@libreinmuebles.app"


def _send_via_brevo(to: str, subject: str, text: str, html: str | None) -> None:
    """Envía por la API HTTPS de Brevo.

    Render Free bloquea el tráfico saliente a los puertos SMTP 25/465/587, así
    que este es el camino de envío en producción. `BREVO_API_KEY` se carga solo
    en el entorno (nunca se versiona).
    """
    settings = get_settings()
    sender_name, sender_email = _sender()
    fallback_html = f"<p>{html_lib.escape(text).replace(chr(10), '<br>')}</p>"

    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": to}],
        "subject": subject,
        "textContent": text,
        "htmlContent": html or fallback_html,
    }
    request = urllib.request.Request(
        BREVO_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "accept": "application/json",
            "api-key": settings.brevo_api_key,
            "content-type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10):
        pass


def send_email(to: str, subject: str, text: str, html: str | None = None) -> None:
    """Envía un correo. En dev sin proveedor lo escribe en consola.

    Best-effort: nunca lanza excepciones, el envío no debe romper el flujo de la API.
    """
    settings = get_settings()

    if settings.brevo_api_key:
        try:
            _send_via_brevo(to, subject, text, html)
        except Exception:  # noqa: BLE001 - best-effort, logueamos y seguimos
            logger.warning("No se pudo enviar el email a %s (%s)", to, subject, exc_info=True)
            return
        logger.info("Email enviado a %s (%s) [Brevo API]", to, subject)
        return

    if not settings.smtp_host:
        logger.info(
            "[EMAIL DEV] Para: %s | Asunto: %s\n%s\n%s",
            to,
            subject,
            text,
            f"HTML: {html}" if html else "",
        )
        return

    message = EmailMessage()
    message["From"] = settings.smtp_from or settings.smtp_user or "no-reply@libreinmuebles.app"
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    if html:
        message.add_alternative(html, subtype="html")

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            if settings.smtp_tls:
                server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
        logger.info("Email enviado a %s (%s) [SMTP]", to, subject)
    except Exception:  # noqa: BLE001 - best-effort, logueamos y seguimos
        logger.warning("No se pudo enviar el email a %s (%s)", to, subject, exc_info=True)
