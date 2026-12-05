"""Panel de administración: revisión de publicaciones, destacados y perfil de dueño."""
from collections.abc import Generator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.main import app
from app.models import Payment, User

OWNER = {
    "email": "dueno_admin@example.com",
    "password": "clave-segura-123",
    "first_name": "Juan",
    "last_name": "Perez",
    "role": "propietario",
    "declaration_titular": True,
    "has_title_or_authorization": True,
    "phone": "3782456789",
}
SEEKER = {
    "email": "buscador_admin@example.com",
    "password": "clave-segura-123",
    "first_name": "Ana",
    "last_name": "Lopez",
    "role": "buscador",
    "declaration_titular": True,
    "has_title_or_authorization": True,
    "phone": "3782456789",
}
STAFF = {
    "email": "staff_admin@example.com",
    "password": "clave-segura-123",
    "first_name": "Moda",
    "last_name": "Radora",
    "role": "buscador",
    "declaration_titular": True,
    "has_title_or_authorization": True,
    "phone": "3782456789",
}
OTHER = {
    "email": "otro_admin@example.com",
    "password": "clave-segura-123",
    "first_name": "Luca",
    "last_name": "Cualquiera",
    "role": "propietario",
    "declaration_titular": True,
    "has_title_or_authorization": True,
    "phone": "3782456789",
}

PROP = {
    "operation_type": "venta",
    "property_type": "casa",
    "title": "Casa en revisión",
    "description": "Casa usada para probar el circuito de moderación de publicaciones.",
    "price": 125000.00,
    "currency": "USD",
    "bedrooms": 3,
    "bathrooms": 2,
    "neighborhood": "Centro",
    "address": "Av. Mitre 120",
}


@pytest.fixture()
def client(tmp_path) -> Generator[tuple[TestClient, sessionmaker], None, None]:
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


def login(client: TestClient, payload: dict) -> str:
    resp = client.post("/auth/login", json={"email": payload["email"], "password": payload["password"]})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def promote_staff(TestSession: sessionmaker, email: str) -> None:
    db = TestSession()
    try:
        user = db.query(User).filter(User.email == email).one()
        user.is_staff = True
        db.commit()
    finally:
        db.close()


def staff_token(client: TestClient, TestSession: sessionmaker) -> str:
    resp = client.post("/auth/register", json=STAFF)
    assert resp.status_code in (201, 409), resp.text
    promote_staff(TestSession, STAFF["email"])
    return login(client, STAFF)


def review_property(client: TestClient, token: str, property_id: int, approve: bool, note: str | None = None):
    return client.patch(
        f"/admin/properties/{property_id}/review",
        json={"approve": approve, "note": note},
        headers=auth(token),
    )


def publish(client: TestClient, token: str, payload: dict | None = None):
    resp = client.post("/properties", json=payload or PROP, headers=auth(token))
    assert resp.status_code == 201, resp.text
    return resp.json()


# --------------------------------------------------------------- perfil dueño


def test_become_owner_requires_declaration_and_enables_publishing(client):
    c, _TestSession = client
    token = register(c, SEEKER)

    # Un buscador no puede publicar hasta activar el perfil de Dueño Directo.
    resp = c.post("/properties", json=PROP, headers=auth(token))
    assert resp.status_code == 403

    resp = c.post("/auth/become-owner", json={"declaration_titular": False, "has_title_or_authorization": True}, headers=auth(token))
    assert resp.status_code == 422

    resp = c.post("/auth/become-owner", json={"declaration_titular": True, "has_title_or_authorization": True}, headers=auth(token))
    assert resp.status_code == 200, resp.text
    assert resp.json()["role"] == "propietario"

    assert c.get("/auth/me", headers=auth(token)).json()["role"] == "propietario"
    publish(c, token)


def test_become_owner_requires_auth(client):
    resp = client[0].post("/auth/become-owner", json={"declaration_titular": True, "has_title_or_authorization": True})
    assert resp.status_code == 401


def test_staff_can_publish_without_changing_role(client):
    c, TestSession = client
    token = staff_token(c, TestSession)
    prop = publish(c, token)
    assert prop["owner_id"] == c.get("/auth/me", headers=auth(token)).json()["id"]


# --------------------------------------------------------------- revisión


def test_publication_within_limit_goes_live_immediately(client):
    """Dentro del límite de publicaciones no hay cola: se publica al instante."""
    c, _TestSession = client
    get_settings().publication_review_required = True
    token = register(c, OWNER)
    prop = publish(c, token)
    assert prop["review_status"] == "aprobada"
    assert c.get("/properties").json()["total"] == 1
    assert c.get(f"/properties/{prop['id']}").status_code == 200


def test_pending_publication_is_hidden_from_public_but_visible_to_owner(client):
    """Solo la publicación que excede el límite queda pendiente de revisión."""
    c, _TestSession = client
    get_settings().publication_review_required = True
    token = register(c, OWNER)
    # Las 3 primeras se publican al instante (la rechazada de antemano no existe).
    publish(c, token, dict(PROP, title="Casa dentro del límite 1"))
    publish(c, token, dict(PROP, title="Casa dentro del límite 2"))
    prop = publish(c, token, dict(PROP, title="Casa en el límite"))
    # La cuarta excede el límite y pasa a la cola de revisión.
    extra = publish(c, token, dict(PROP, title="Casa fuera del límite"))
    assert extra["review_status"] == "pendiente"
    assert prop["review_status"] == "aprobada"

    feed = c.get("/properties").json()
    assert feed["total"] == 3
    assert c.get(f"/properties/{extra['id']}").status_code == 404

    detail = c.get(f"/properties/{extra['id']}", headers=auth(token))
    assert detail.status_code == 200
    assert detail.json()["review_status"] == "pendiente"

    mine = c.get("/properties/mine", headers=auth(token)).json()
    assert mine[0]["review_status"] == "pendiente"


def test_staff_approves_publication_and_it_appears_in_feed(client):
    c, TestSession = client
    get_settings().publication_review_required = True
    token = register(c, OWNER)
    # Ocupamos el límite para forzar revisión en la nueva publicación.
    for i in range(3):
        publish(c, token, dict(PROP, title=f"Casa para llenar el límite {i}"))
    prop = publish(c, token, dict(PROP, title="Casa fuera del límite"))
    assert prop["review_status"] == "pendiente"
    admin = staff_token(c, TestSession)

    resp = review_property(c, admin, prop["id"], approve=True)
    assert resp.status_code == 200, resp.text
    assert resp.json()["review_status"] == "aprobada"

    feed = c.get("/properties").json()
    assert [item["id"] for item in feed["items"]][:3] == [
        2, 3, prop["id"]
    ] or prop["id"] in [item["id"] for item in feed["items"]]

    # Aprobar dos veces → 409.
    assert review_property(c, admin, prop["id"], approve=True).status_code == 409


def test_rejected_publication_can_be_republished_for_free(client):
    c, TestSession = client
    settings = get_settings()
    settings.publication_review_required = True
    settings.payments_required = False
    token = register(c, OWNER)
    admin = staff_token(c, TestSession)

    # Ocupamos el límite para que la siguiente publicación pase a revisión.
    for i in range(3):
        publish(c, token, dict(PROP, title=f"Casa para llenar el límite {i}"))
    prop = publish(c, token, dict(PROP, title="Casa fuera del límite"))
    assert prop["publication_paid"] is False

    resp = review_property(c, admin, prop["id"], approve=False, note="Fotos borrosas")
    assert resp.status_code == 200, resp.text
    assert resp.json()["review_status"] == "rechazada"
    assert resp.json()["review_note"] == "Fotos borrosas"

    # La rechazada deja de contar contra el límite: hay 3 vigentes → nueva pendiente.
    second = publish(c, token, dict(PROP, title="Casa corregida y republicada"))
    assert second["publication_paid"] is False
    assert second["review_status"] == "pendiente"
    assert second["id"] != prop["id"]

    # El staff aprueba la segunda; la rechazada sigue sin contar.
    review_property(c, admin, second["id"], approve=True)

    # Sigue sobre el límite: la nueva va a la cola en vez de bloquearse con 409.
    third = publish(c, token, dict(PROP, title="Otra casa del dueño"))
    assert third["review_status"] == "pendiente"

    # Editar la rechazada la devuelve a revisión sin costo (sigue sobre el límite).
    resp = c.put(
        f"/properties/{prop['id']}",
        json={"description": "Corrección de la publicación rechazada."},
        headers=auth(token),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["review_status"] == "pendiente"


def test_editing_rejected_publication_within_limit_approves_it(client):
    """Si el dueño deja de estar sobre el límite, la corrección se aprueba al instante."""
    c, TestSession = client
    get_settings().publication_review_required = True
    token = register(c, OWNER)
    for i in range(3):
        publish(c, token, dict(PROP, title=f"Casa para llenar el límite {i}"))
    prop = publish(c, token, dict(PROP, title="Casa fuera del límite"))
    admin = staff_token(c, TestSession)
    review_property(c, admin, prop["id"], approve=False, note="Falta la dirección exacta")

    # Eliminó una de las vigentes: ya no excede el límite.
    mine = c.get("/properties/mine", headers=auth(token)).json()
    c.delete(f"/properties/{mine[-1]['id']}", headers=auth(token))

    resp = c.put(
        f"/properties/{prop['id']}",
        json={"description": "Casa corregida, ya no excede el límite."},
        headers=auth(token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["review_status"] == "aprobada"
    assert c.get(f"/properties/{prop['id']}").status_code == 200


def test_editing_rejected_publication_returns_it_to_the_queue(client):
    c, TestSession = client
    get_settings().publication_review_required = True
    token = register(c, OWNER)
    for i in range(3):
        publish(c, token, dict(PROP, title=f"Casa para llenar el límite {i}"))
    prop = publish(c, token, dict(PROP, title="Casa fuera del límite"))
    admin = staff_token(c, TestSession)
    review_property(c, admin, prop["id"], approve=False, note="Falta la dirección exacta")

    resp = c.put(
        f"/properties/{prop['id']}",
        json={"description": "Casa en revisión, con la dirección exacta corregida."},
        headers=auth(token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["review_status"] == "pendiente"
    assert body["review_note"] is None

    mine = c.get("/properties/mine", headers=auth(token)).json()
    assert mine[0]["review_status"] == "pendiente"
    assert mine[0]["review_note"] is None


def test_cannot_review_without_staff(client):
    c, _TestSession = client
    get_settings().publication_review_required = True
    token = register(c, OWNER)
    for i in range(3):
        publish(c, token, dict(PROP, title=f"Casa para llenar el límite {i}"))
    prop = publish(c, token, dict(PROP, title="Casa fuera del límite"))
    assert prop["review_status"] == "pendiente"
    assert review_property(c, token, prop["id"], approve=True).status_code == 403
    assert review_property(c, "no-es-un-token", prop["id"], approve=True).status_code == 401
    assert review_property(c, "", prop["id"], approve=True).status_code == 401


def test_editing_rejected_publication_returns_it_to_the_queue(client):
    c, TestSession = client
    get_settings().publication_review_required = True
    token = register(c, OWNER)
    for i in range(3):
        publish(c, token, dict(PROP, title=f"Casa para llenar el límite {i}"))
    prop = publish(c, token, dict(PROP, title="Casa fuera del límite"))
    admin = staff_token(c, TestSession)
    review_property(c, admin, prop["id"], approve=False, note="Falta la dirección exacta")

    resp = c.put(
        f"/properties/{prop['id']}",
        json={"description": "Casa en revisión, con la dirección exacta corregida."},
        headers=auth(token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["review_status"] == "pendiente"
    assert body["review_note"] is None

    mine = c.get("/properties/mine", headers=auth(token)).json()
    assert mine[0]["review_status"] == "pendiente"
    assert mine[0]["review_note"] is None


def test_cannot_review_without_staff(client):
    c, _TestSession = client
    token = register(c, OWNER)
    prop = publish(c, token)
    assert review_property(c, token, prop["id"], approve=True).status_code == 403
    assert review_property(c, "no-es-un-token", prop["id"], approve=True).status_code == 401
    assert review_property(c, "", prop["id"], approve=True).status_code == 401


# --------------------------------------------------------------- destacados


def test_featured_is_independent_from_review(client):
    c, TestSession = client
    get_settings().publication_review_required = True
    token = register(c, OWNER)
    for i in range(3):
        publish(c, token, dict(PROP, title=f"Casa para llenar el límite {i}"))
    prop = publish(c, token, dict(PROP, title="Casa fuera del límite"))
    admin = staff_token(c, TestSession)
    assert prop["review_status"] == "pendiente"

    # Destacar una publicación pendiente NO la aprueba.
    resp = c.patch(
        f"/admin/properties/{prop['id']}/featured",
        json={"featured": True, "days": 15},
        headers=auth(admin),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["featured_until"] is not None
    assert body["review_status"] == "pendiente"
    assert c.get("/properties").json()["total"] == 3

    # Quitar el destacado tampoco toca la revisión.
    resp = c.patch(
        f"/admin/properties/{prop['id']}/featured",
        json={"featured": False},
        headers=auth(admin),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["featured_until"] is None
    assert resp.json()["review_status"] == "pendiente"


def test_featured_only_lists_and_sorts_first(client):
    c, TestSession = client
    token = register(c, OWNER)
    plain = publish(c, token, dict(PROP, title="Casa sin destacar"))
    featured = publish(c, token, dict(PROP, title="Casa destacada"))
    admin = staff_token(c, TestSession)

    resp = c.patch(
        f"/admin/properties/{featured['id']}/featured",
        json={"featured": True},
        headers=auth(admin),
    )
    assert resp.status_code == 200, resp.text

    only = c.get("/admin/properties?featured_only=true", headers=auth(admin)).json()
    assert [item["id"] for item in only["items"]] == [featured["id"]]

    feed = c.get("/properties").json()
    assert feed["items"][0]["id"] == featured["id"]
    assert feed["items"][1]["id"] == plain["id"]


def test_featured_requires_staff(client):
    c, _TestSession = client
    token = register(c, OWNER)
    prop = publish(c, token)
    resp = c.patch(
        f"/admin/properties/{prop['id']}/featured",
        json={"featured": True},
        headers=auth(token),
    )
    assert resp.status_code == 403


# --------------------------------------------------------------- panel


def test_admin_overview_and_filters(client):
    c, TestSession = client
    get_settings().publication_review_required = True
    token = register(c, OWNER)
    for i in range(3):
        publish(c, token, dict(PROP, title=f"Casa para llenar el límite {i}"))
    prop = publish(c, token, dict(PROP, title="Casa fuera del límite"))
    admin = staff_token(c, TestSession)
    review_property(c, admin, prop["id"], approve=True)

    overview = c.get("/admin/overview", headers=auth(admin))
    assert overview.status_code == 200
    body = overview.json()
    assert body["total_publications"] == 4
    assert body["pending_publications"] == 0
    assert body["total_users"] == 2

    approved = c.get("/admin/properties?review_status=aprobada", headers=auth(admin)).json()
    assert approved["total"] == 4
    pending = c.get("/admin/properties?review_status=pendiente", headers=auth(admin)).json()
    assert pending["total"] == 0

    searched = c.get("/admin/properties?q=fuera", headers=auth(admin)).json()
    assert searched["total"] == 1

    item = approved["items"][0]
    assert item["owner_email"] == OWNER["email"]
    assert item["owner_name"] == "Juan Perez"
    assert Decimal(item["price"]) == Decimal("125000.00")


def test_admin_endpoints_require_staff(client):
    c, _TestSession = client
    token = register(c, OWNER)
    prop = publish(c, token)

    assert c.get("/admin/overview").status_code == 401
    assert c.get("/admin/overview", headers=auth(token)).status_code == 403
    assert c.get("/admin/properties").status_code == 401
    assert c.get("/admin/properties", headers=auth(token)).status_code == 403
    assert c.patch(
        f"/admin/properties/{prop['id']}/review", json={"approve": True}, headers=auth(token)
    ).status_code == 403


def test_owner_cannot_see_other_peoples_pending_publication(client):
    c, _TestSession = client
    get_settings().publication_review_required = True
    owner_token = register(c, OWNER)
    for i in range(3):
        publish(c, owner_token, dict(PROP, title=f"Casa para llenar el límite {i}"))
    prop = publish(c, owner_token, dict(PROP, title="Casa fuera del límite"))
    assert prop["review_status"] == "pendiente"
    other_token = register(c, OTHER)

    assert c.get(f"/properties/{prop['id']}", headers=auth(other_token)).status_code == 404


def test_review_status_defaults_to_approved_when_moderation_off(client):
    c, _TestSession = client
    token = register(c, OWNER)
    prop = publish(c, token)
    assert prop["review_status"] == "aprobada"
    assert c.get("/properties").json()["total"] == 1


def test_review_unknown_property_returns_404(client):
    c, TestSession = client
    admin = staff_token(c, TestSession)
    assert review_property(c, admin, 9999, approve=True).status_code == 404


def test_admin_can_change_property_status(client):
    c, TestSession = client
    owner = register(c, OWNER)
    prop = publish(c, owner)
    admin = staff_token(c, TestSession)

    resp = c.patch(
        f"/api/admin/properties/{prop['id']}/status",
        json={"status": "alquilada"},
        headers=auth(admin),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "alquilada"

    # El dueño ve el estado actualizado
    detail = c.get(f"/properties/{prop['id']}", headers=auth(owner)).json()
    assert detail["status"] == "alquilada"


def test_change_property_status_requires_staff(client):
    c, _TestSession = client
    owner = register(c, OWNER)
    prop = publish(c, owner)

    resp = c.patch(
        f"/api/admin/properties/{prop['id']}/status",
        json={"status": "alquilada"},
        headers=auth(owner),
    )
    assert resp.status_code in (401, 403), resp.text
