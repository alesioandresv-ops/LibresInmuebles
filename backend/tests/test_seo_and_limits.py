from fastapi.testclient import TestClient

from app.api.ratelimit import clear_rate_limits
from app.core.config import get_settings
from app.core.database import Base, build_engine, get_db
from app.main import app
from sqlalchemy.orm import sessionmaker


def _make_client(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path/'t.db'}")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    client = TestClient(app)
    return client, engine


def test_sitemap_and_share(tmp_path):
    client, engine = _make_client(tmp_path)
    try:
        r = client.get("/sitemap.xml")
        assert r.status_code == 200
        assert "urlset" in r.text
        assert "/legal" in r.text

        r = client.get("/share/properties/999999")
        assert r.status_code == 404
        assert "og:title" in r.text
        # La URL base depende de FRONTEND_URL (en tests suele ser localhost)
        assert "/properties/999999" in r.text
        assert "og:image" in r.text
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_inquiry_rate_limit(tmp_path):
    client, engine = _make_client(tmp_path)
    settings = get_settings()
    old = settings.rate_limit_enabled
    settings.rate_limit_enabled = True
    clear_rate_limits()
    try:
        # register + login
        reg = client.post(
            "/auth/register",
            json={
                "email": "a@a.com",
                "password": "clave-segura-123",
                "first_name": "A",
                "last_name": "B",
                "role": "buscador",
                "phone": "",
            },
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        # create owner + property
        owner = client.post(
            "/auth/register",
            json={
                "email": "o@o.com",
                "password": "clave-segura-123",
                "first_name": "O",
                "last_name": "W",
                "role": "propietario",
                "phone": "111222333",
                "declaration_titular": True,
                "has_title_or_authorization": True,
            },
        )
        ot = owner.json()["access_token"]
        prop = client.post(
            "/properties",
            headers={"Authorization": f"Bearer {ot}"},
            json={
                "operation_type": "venta",
                "property_type": "casa",
                "title": "Casa test",
                "description": "Descripcion suficiente para pasar validacion.",
                "price": 100,
                "currency": "ARS",
                "neighborhood": "Centro",
                "address": "Calle 1",
            },
        )
        assert prop.status_code == 201
        pid = prop.json()["id"]

        # hit per-user limit (10/min)
        last = None
        for i in range(12):
            last = client.post(
                "/inquiries",
                headers=headers,
                json={"property_id": pid, "message": f"Hola consulta {i}"},
            )
        assert last.status_code == 429
        assert "Retry-After" in last.headers
    finally:
        settings.rate_limit_enabled = old
        clear_rate_limits()
        app.dependency_overrides.clear()
        engine.dispose()
