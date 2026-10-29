"""Monetización: gate de publicación por pago, destacados y panel de pagos staff."""
from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import Base, get_db
from app.main import app
from app.models import Payment, Property, User
from app.models.enums import PaymentKind, PaymentStatus

OWNER = {
    "email": "dueno_pay@example.com",
    "password": "clave-segura-123",
    "first_name": "Juan",
    "last_name": "Perez",
    "role": "propietario",
    "declaration_titular": True,
}
STAFF = {
    "email": "staff_pay@example.com",
    "password": "clave-segura-123",
    "first_name": "Moda",
    "last_name": "Radora",
    "role": "buscador",
    "declaration_titular": True,
}
SEEKER = {
    "email": "tercero_pay@example.com",
    "password": "clave-segura-123",
    "first_name": "Luca",
    "last_name": "Cualquiera",
    "role": "buscador",
    "declaration_titular": True,
}

PROP = {
    "operation_type": "alquiler_permanente",
    "property_type": "departamento",
    "title": "Depto para pago de publicación",
    "description": "Departamento usado para probar el flujo de pagos obligatorios.",
    "price": 250000.00,
    "currency": "ARS",
    "neighborhood": "Centro",
    "address": "Belgrano 500",
}


@pytest.fixture()
def client(tmp_path) -> Generator[tuple[TestClient, sessionmaker], None, None]:
    from app.core.config import get_settings

    get_settings().payments_required = True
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
        yield test_client, TestSession
    app.dependency_overrides.clear()
    engine.dispose()


def register(client: TestClient, payload: dict) -> str:
    resp = client.post("/auth/register", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def review_payment_api(
    client: TestClient, TestSession: sessionmaker, payment_id: int, approve: bool = True
) -> None:
    """Aprueba/rechaza un pago por la API, como lo haría el staff real."""
    staff_token = promote_and_login_staff(client, TestSession)
    resp = client.patch(
        f"/payments/{payment_id}/review",
        json={"approve": approve, "note": "Verificado en test"},
        headers=auth(staff_token),
    )
    assert resp.status_code == 200, resp.text


def promote_staff(TestSession: sessionmaker, email: str) -> None:
    """Marca is_staff=True en la BD para el usuario dado."""
    db = TestSession()
    try:
        user = db.query(User).filter(User.email == email).one()
        user.is_staff = True
        db.commit()
    finally:
        db.close()


def promote_and_login_staff(client: TestClient, TestSession: sessionmaker) -> str:
    """Registra (si no existe) al usuario STAFF, lo promue y devuelve su token."""
    resp = client.post("/auth/register", json=STAFF)
    assert resp.status_code in (201, 409), resp.text
    promote_staff(TestSession, STAFF["email"])
    return login(client, STAFF)


def login(client: TestClient, payload: dict) -> str:
    resp = client.post("/auth/login", json={"email": payload["email"], "password": payload["password"]})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def approve_payment(TestSession: sessionmaker, payment_id: int, approve: bool = True) -> None:
    """Placeholder: la aprobación real va por la API; se reemplazó por review_payment_api."""
    raise NotImplementedError("usar review_payment_api(client, TestSession, payment_id, approve)")


def last_payment_id(TestSession: sessionmaker) -> int:
    db = TestSession()
    try:
        return db.query(Payment).order_by(Payment.id.desc()).first().id
    finally:
        db.close()


def test_payment_config_public(client):
    c, _TestSession = client
    resp = c.get("/payments/config")
    assert resp.status_code == 200
    body = resp.json()
    assert Decimal(body["publication_price"]) == Decimal("30000")
    assert Decimal(body["featured_price_monthly"]) == Decimal("50000")


def test_cannot_publish_without_payment(client):
    token = register(client[0], OWNER)
    resp = client[0].post("/properties", json=PROP, headers=auth(token))
    assert resp.status_code == 402
    assert "pago" in resp.json()["detail"].lower()


def test_pending_payment_does_not_enable_publishing(client):
    c, TestSession = client
    token = register(c, OWNER)
    resp = c.post(
        "/payments",
        json={"kind": "publicacion", "reference": "TRF-001234"},
        headers=auth(token),
    )
    assert resp.status_code == 201, resp.text
    payment = resp.json()
    assert payment["status"] == "pendiente"
    assert Decimal(payment["amount"]) == Decimal("30000")
    assert payment["property_id"] is None

    # Sigue sin poder publicar: el pago está pendiente, no aprobado.
    resp = c.post("/properties", json=PROP, headers=auth(token))
    assert resp.status_code == 402

    # No permite declarar otro crédito de publicación mientras hay uno abierto.
    dup = c.post("/payments", json={"kind": "publicacion", "reference": "TRF-567890"}, headers=auth(token))
    assert dup.status_code == 409


def test_full_publish_flow_after_approved_payment(client):
    c, TestSession = client
    token = register(c, OWNER)

    c.post("/payments", json={"kind": "publicacion", "reference": "TRF-009999"}, headers=auth(token))
    review_payment_api(c, TestSession, last_payment_id(TestSession))

    resp = c.post("/properties", json=PROP, headers=auth(token))
    assert resp.status_code == 201, resp.text
    prop = resp.json()
    assert prop["publication_paid"] is True

    # El crédito quedó consumido: no puede publicar otra sin pagar de nuevo.
    resp = c.post("/properties", json=dict(PROP, title="Segunda publicación distinta"), headers=auth(token))
    assert resp.status_code == 402


def test_rejected_payment_never_enables_publishing(client):
    c, TestSession = client
    token = register(c, OWNER)
    c.post("/payments", json={"kind": "publicacion", "reference": "TRF-000001"}, headers=auth(token))
    review_payment_api(c, TestSession, last_payment_id(TestSession), approve=False)

    resp = c.post("/properties", json=PROP, headers=auth(token))
    assert resp.status_code == 402

    # Rechazado libera el cupo: puede declarar otro pago.
    resp = c.post("/payments", json={"kind": "publicacion", "reference": "TRF-000002"}, headers=auth(token))
    assert resp.status_code == 201


def test_featured_flow_monthly(client):
    c, TestSession = client
    token = register(c, OWNER)

    # Publica con crédito aprobado.
    c.post("/payments", json={"kind": "publicacion", "reference": "TRF-100000"}, headers=auth(token))
    review_payment_api(c, TestSession, last_payment_id(TestSession))
    prop = c.post("/properties", json=PROP, headers=auth(token)).json()

    # Declara y staff aprueba el destacado.
    c.post(
        "/payments",
        json={"kind": "destacado", "reference": "TRF-200000", "property_id": prop["id"]},
        headers=auth(token),
    )
    review_payment_api(c, TestSession, last_payment_id(TestSession))

    detail = c.get(f"/properties/{prop['id']}").json()
    assert detail["featured_until"] is not None

    # Los destacados aparecen primero en el feed.
    feed = c.get("/properties").json()
    assert feed["items"][0]["id"] == prop["id"]

    # Renovación: un segundo mes se suma desde el vencimiento actual.
    before = datetime.fromisoformat(detail["featured_until"].replace("Z", "+00:00"))
    c.post(
        "/payments",
        json={"kind": "destacado", "reference": "TRF-300000", "property_id": prop["id"]},
        headers=auth(token),
    )
    review_payment_api(c, TestSession, last_payment_id(TestSession))
    after = datetime.fromisoformat(
        c.get(f"/properties/{prop['id']}").json()["featured_until"].replace("Z", "+00:00")
    )
    delta_days = (after - before).days
    assert 28 <= delta_days <= 31


def test_featured_payment_requires_own_property(client):
    c, TestSession = client
    owner_token = register(c, OWNER)
    seeker_token = register(c, SEEKER)

    c.post("/payments", json={"kind": "publicacion", "reference": "TRF-400000"}, headers=auth(owner_token))
    review_payment_api(c, TestSession, last_payment_id(TestSession))
    prop = c.post("/properties", json=PROP, headers=auth(owner_token)).json()

    resp = c.post(
        "/payments",
        json={"kind": "destacado", "reference": "TRF-400001", "property_id": prop["id"]},
        headers=auth(seeker_token),
    )
    assert resp.status_code == 403


def test_staff_payment_queue_and_review(client):
    c, TestSession = client
    token = register(c, OWNER)
    c.post("/payments", json={"kind": "publicacion", "reference": "TRF-500000"}, headers=auth(token))
    payment_id = last_payment_id(TestSession)
    staff_token = promote_and_login_staff(c, TestSession)

    # No staff → 403
    resp = c.get("/payments", headers=auth(token))
    assert resp.status_code == 403

    resp = c.get("/payments", headers=auth(staff_token))
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["payer_email"] == OWNER["email"]
    assert item["property_title"] is None or item["property_title"] is None  # crédito sin propiedad

    resp = c.patch(
        f"/payments/{payment_id}/review",
        json={"approve": True, "note": "Transferencia verificada"},
        headers=auth(staff_token),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "aprobado"
    assert resp.json()["reviewer_email"] == STAFF["email"]

    # Re-revisar → 409
    resp = c.patch(
        f"/payments/{payment_id}/review",
        json={"approve": False},
        headers=auth(staff_token),
    )
    assert resp.status_code == 409


def test_staff_sees_property_title_in_queue(client):
    c, TestSession = client
    token = register(c, OWNER)
    c.post("/payments", json={"kind": "publicacion", "reference": "TRF-600000"}, headers=auth(token))
    review_payment_api(c, TestSession, last_payment_id(TestSession))
    prop = c.post("/properties", json=PROP, headers=auth(token)).json()

    c.post(
        "/payments",
        json={"kind": "destacado", "reference": "TRF-600001", "property_id": prop["id"]},
        headers=auth(token),
    )
    staff_token = promote_and_login_staff(c, TestSession)

    queue = c.get("/payments?status=pendiente", headers=auth(staff_token)).json()
    assert queue["total"] == 1
    assert queue["items"][0]["property_title"] == PROP["title"]


def test_payment_requires_auth(client):
    resp = client[0].post("/payments", json={"kind": "publicacion", "reference": "TRF-777777"})
    assert resp.status_code == 401


def test_mine_lists_payments(client):
    c, TestSession = client
    token = register(c, OWNER)
    c.post("/payments", json={"kind": "publicacion", "reference": "TRF-800000"}, headers=auth(token))
    resp = c.get("/payments/mine", headers=auth(token))
    assert resp.status_code == 200
    assert len(resp.json()) == 1
