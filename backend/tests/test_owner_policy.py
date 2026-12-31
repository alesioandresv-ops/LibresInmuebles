"""Política Dueño Directo: teléfono obligatorio, título/autorización y anti-duplicados."""

from collections.abc import Generator
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import Base, get_db
from app.core.phones import normalize_phone
from app.main import app

OWNER = {
    "email": "dueno_politica@example.com",
    "password": "clave-segura-123",
    "first_name": "Juan",
    "last_name": "Perez",
    "role": "propietario",
    "declaration_titular": True,
    "has_title_or_authorization": True,
    "phone": "3782456789",
}
PROP = {
    "operation_type": "venta",
    "property_type": "casa",
    "title": "Casa en el centro",
    "description": "Casa amplia a metros de la plaza, lista para habitar.",
    "price": 125000.00,
    "currency": "ARS",
    "neighborhood": "Centro",
    "address": "Av. Mitre 120",
    "contact_whatsapp": "3782456789",
}


@pytest.fixture()
def client(tmp_path) -> Generator[TestClient, None, None]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestSession: sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def register(client: TestClient, payload: dict) -> tuple[int, dict]:
    resp = client.post("/auth/register", json=payload)
    return resp.status_code, resp.json()


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def token_for(client: TestClient, payload: dict) -> str:
    status, body = register(client, payload)
    assert status == 201, body
    return body["access_token"]


def image_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (32, 32), (120, 180, 220)).save(buf, format="PNG")
    return buf.getvalue()


def test_normalize_phone_acepta_formatos_internacionales():
    assert normalize_phone("+5493772440937") == "3772440937"
    assert normalize_phone("+54 9 377 256-3783") == "3772563783"
    assert normalize_phone("3772 408 181") == "3772408181"
    assert normalize_phone(None) is None


def test_registro_exige_telefono_para_dueno(client):
    status, body = register(client, dict(OWNER, phone=""))
    assert status == 400
    assert "teléfono" in body["detail"].lower()


def test_registro_buscador_permite_telefono_vacio(client):
    status, body = register(
        client,
        {
            "email": "buscador_sin_tel@example.com",
            "password": "clave-segura-123",
            "first_name": "Ana",
            "last_name": "Lopez",
            "role": "buscador",
            "phone": "",
        },
    )
    assert status == 201, body
    assert body["user"]["role"] == "buscador"


def test_registro_rechaza_numero_de_inmobiliaria(client):
    status, body = register(client, dict(OWNER, phone="+5493772440937"))
    assert status == 400
    assert "inmobiliaria" in body["detail"].lower()


def test_registro_rechaza_owner_sin_titulo_o_autorizacion(client):
    status, body = register(client, dict(OWNER, has_title_or_authorization=False))
    assert status == 400
    assert "titulo" in body["detail"].lower() or "título" in body["detail"].lower()


def test_registro_buscador_no_declara_titularidad(client):
    status, body = register(
        client,
        {
            "email": "busca_politica@example.com",
            "password": "clave-segura-123",
            "first_name": "Ana",
            "last_name": "Lopez",
            "role": "buscador",
            "phone": "3782456789",
        },
    )
    assert status == 201, body
    assert body["user"]["declaration_titular"] is False
    assert body["user"]["has_title_or_authorization"] is False


def test_become_owner_rechaza_sin_titulo(client):
    token = token_for(
        client,
        {
            "email": "activar_politica@example.com",
            "password": "clave-segura-123",
            "first_name": "Ana",
            "last_name": "Lopez",
            "role": "buscador",
            "phone": "3782456789",
        },
    )
    resp = client.post(
        "/auth/become-owner",
        json={"declaration_titular": True, "has_title_or_authorization": False},
        headers=auth(token),
    )
    assert resp.status_code == 422


def test_limite_de_tres_publicaciones_vigentes(client):
    """Las 3 primeras se publican al instante; la cuarta excede el límite."""
    token = token_for(client, OWNER)
    for i in range(3):
        resp = client.post(
            "/properties",
            json=dict(PROP, title=f"Casa en el centro {i}"),
            headers=auth(token),
        )
        assert resp.status_code == 201, resp.text
    resp = client.post("/properties", json=dict(PROP, title="Casa número cuatro"), headers=auth(token))
    assert resp.status_code == 409
    assert "3 publicaciones" in resp.json()["detail"]


def test_rechaza_titulo_duplicado_del_mismo_dueno(client):
    token = token_for(client, OWNER)
    assert client.post("/properties", json=PROP, headers=auth(token)).status_code == 201
    resp = client.post("/properties", json=dict(PROP, title="  casa EN EL centro  "), headers=auth(token))
    assert resp.status_code == 409


def test_rechaza_contacto_repetido_de_otro_dueno(client):
    token = token_for(client, OWNER)
    assert client.post("/properties", json=PROP, headers=auth(token)).status_code == 201

    other = token_for(client, dict(OWNER, email="otra_politica@example.com"))
    resp = client.post(
        "/properties",
        json=dict(PROP, title="Otra casa, mismo contacto", contact_whatsapp="+549 3782 456789"),
        headers=auth(other),
    )
    assert resp.status_code == 409


def test_rechaza_foto_duplicada_de_otra_publicacion(client):
    token = token_for(client, OWNER)
    first = client.post("/properties", json=PROP, headers=auth(token)).json()
    assert client.post(
        f"/properties/{first['id']}/images",
        files={"file": ("casa.png", image_bytes(), "image/png")},
        headers=auth(token),
    ).status_code == 201

    second = client.post(
        "/properties", json=dict(PROP, title="Segunda casa"), headers=auth(token)
    ).json()
    resp = client.post(
        f"/properties/{second['id']}/images",
        files={"file": ("casa-copied.png", image_bytes(), "image/png")},
        headers=auth(token),
    )
    assert resp.status_code == 409
