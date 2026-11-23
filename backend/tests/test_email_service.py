import json
import logging
from types import SimpleNamespace

from app.services import email_service


class _FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_brevo_api_envia_por_https(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["headers"] = request.headers
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return _FakeResponse()

    monkeypatch.setattr(email_service, "get_settings", lambda: SimpleNamespace(
        brevo_api_key="clave-de-prueba",
        smtp_from="LibreInmuebles <no-reply@libreinmuebles.com.ar>",
        smtp_host="",
        smtp_port=587,
        smtp_user="",
        smtp_password="",
        smtp_tls=True,
    ))
    monkeypatch.setattr(email_service.urllib.request, "urlopen", fake_urlopen)

    email_service.send_email("dueno@example.com", "Asunto", "Cuerpo", "<p>Cuerpo</p>")

    assert captured["headers"]["Api-key"] == "clave-de-prueba"
    assert captured["payload"]["sender"] == {
        "name": "LibreInmuebles",
        "email": "no-reply@libreinmuebles.com.ar",
    }
    assert captured["payload"]["to"] == [{"email": "dueno@example.com"}]
    assert captured["payload"]["htmlContent"] == "<p>Cuerpo</p>"


def test_sin_proveedor_solo_loguea(monkeypatch, caplog):
    monkeypatch.setattr(email_service, "get_settings", lambda: SimpleNamespace(
        brevo_api_key="",
        smtp_from="",
        smtp_host="",
        smtp_port=587,
        smtp_user="",
        smtp_password="",
        smtp_tls=True,
    ))

    with caplog.at_level(logging.INFO, logger="libreinmuebles"):
        email_service.send_email("dueno@example.com", "Asunto", "Cuerpo")

    assert any("[EMAIL DEV]" in record.message for record in caplog.records)
