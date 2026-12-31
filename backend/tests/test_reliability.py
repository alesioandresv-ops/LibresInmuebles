"""Tests de confiabilidad, seguridad, privacidad e integridad transaccional."""
from collections.abc import Generator
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import UploadFile
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker
from starlette.datastructures import Headers

from app.api import ratelimit
from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.migrations import MigrationLockTimeout, get_migration_status
from app.main import app
from app.models import (
    Inquiry,
    InquiryReply,
    Payment,
    Property,
    PropertyImage,
    Report,
    User,
)
from app.models.enums import PaymentKind, PaymentStatus, ReportReason, UserRole
from app.services.property_service import PropertyService
from app.services.storage_service import StorageService


@pytest.fixture()
def env(tmp_path) -> Generator[tuple[TestClient, sessionmaker], None, None]:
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

    old_upload = get_settings().upload_dir
    get_settings().upload_dir = str(tmp_path / "uploads")
    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client, TestSession
    finally:
        app.dependency_overrides.clear()
        get_settings().upload_dir = old_upload
        engine.dispose()


def _register(client: TestClient, email: str, role: str = "propietario", phone: str = "3782456789") -> str:
    resp = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": "clave-segura-123",
            "first_name": "Nombre",
            "last_name": "Apellido",
            "role": role,
            "phone": phone,
            "declaration_titular": True,
            "has_title_or_authorization": True,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _promote(TestSession: sessionmaker, email: str, staff: bool = True) -> int:
    db = TestSession()
    try:
        u = db.query(User).filter(User.email == email).one()
        u.is_staff = staff
        db.commit()
        return u.id
    finally:
        db.close()


def _staff_login(client: TestClient, TestSession: sessionmaker, email: str = "root@example.com") -> tuple[str, int]:
    token = _register(client, email, role="buscador")
    uid = _promote(TestSession, email, True)
    token = client.post("/auth/login", json={"email": email, "password": "clave-segura-123"}).json()["access_token"]
    return token, uid


_PHONE_SEQ = 100


def _make_prop(client: TestClient, token: str, title: str = "Casa confiable en el centro") -> dict:
    global _PHONE_SEQ
    _PHONE_SEQ += 1
    resp = client.post(
        "/properties",
        json={
            "operation_type": "venta",
            "property_type": "casa",
            "title": title,
            "description": "Descripción suficientemente larga para tests.",
            "price": 100000,
            "currency": "ARS",
            "neighborhood": "Centro",
            "address": "Belgrano 123",
            "contact_whatsapp": f"378255{_PHONE_SEQ:04d}",
        },
        headers=_auth(token),
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _jpeg_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (20, 20), (30, 120, 200)).save(buf, format="JPEG")
    return buf.getvalue()


# ------------------------------------------------------------- healthchecks


def test_health_liveness_no_toca_base(env):
    client, _ = env

    def broken_db():
        raise OperationalError("SELECT 1", {}, Exception("supabase paused"))

    app.dependency_overrides[get_db] = broken_db
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_health_db_ok_y_alias_ready(env):
    client, _ = env
    for path in ("/health/db", "/ready"):
        resp = client.get(path)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["status"] == "ok"
        assert body["database"] == "ok"


def test_health_db_503_si_base_falla_sin_filtrar_detalles(env):
    client, _ = env

    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT id FROM properties", {}, Exception("password=secreto123"))

        def rollback(self):
            pass

    def override():
        yield BrokenSession()

    app.dependency_overrides[get_db] = override
    resp = client.get("/health/db")
    assert resp.status_code == 503
    assert resp.headers["Retry-After"] == "15"
    assert resp.json()["status"] == "degraded"
    assert resp.json()["database"] == "error"
    assert "secreto" not in resp.text


def test_health_db_503_si_migraciones_en_error(env, monkeypatch):
    client, _ = env
    monkeypatch.setattr("app.api.routes.health.get_migration_status", lambda: {"status": "error"})
    resp = client.get("/health/db")
    assert resp.status_code == 503
    assert resp.headers["Retry-After"] == "30"
    assert resp.json() == {"status": "degraded", "database": "ok", "migrations": "error"}


# ------------------------------------------------------------- migraciones


def test_migraciones_reintentan_errores_transitorios(monkeypatch):
    from app.core import migrations

    calls = {"n": 0}
    monkeypatch.setattr(get_settings(), "db_auto_migrate", True)
    monkeypatch.setattr(get_settings(), "db_migration_max_attempts", 3)
    monkeypatch.setattr(migrations.time, "sleep", lambda _: None)

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise OperationalError("connect", {}, Exception("connection refused"))

    monkeypatch.setattr(migrations, "run_migrations_once", flaky)
    migrations._run_with_retries()
    assert calls["n"] == 3
    assert get_migration_status()["status"] == "ok"


def test_migraciones_lock_timeout_y_error_determinista(monkeypatch):
    from app.core import migrations

    monkeypatch.setattr(get_settings(), "db_migration_max_attempts", 2)
    monkeypatch.setattr(migrations.time, "sleep", lambda _: None)

    def always_locked():
        raise MigrationLockTimeout("otra instancia migrando")

    monkeypatch.setattr(migrations, "run_migrations_once", always_locked)
    migrations._run_with_retries()
    assert get_migration_status()["status"] == "error"

    def deterministic_failure():
        raise RuntimeError("syntax error en migracion")

    monkeypatch.setattr(migrations, "run_migrations_once", deterministic_failure)
    migrations._run_with_retries()
    assert get_migration_status()["status"] == "error"


# ------------------------------------------------------------- rate limiter


def test_rate_limiter_ventana_y_tope_de_memoria(monkeypatch):
    ratelimit.clear_rate_limits()
    assert ratelimit.rate_allow("ip:1", limit=2, window_seconds=0.2) is True
    assert ratelimit.rate_allow("ip:1", limit=2, window_seconds=0.2) is True
    assert ratelimit.rate_allow("ip:1", limit=2, window_seconds=0.2) is False

    import time

    time.sleep(0.21)
    assert ratelimit.rate_allow("ip:1", limit=2, window_seconds=0.2) is True

    monkeypatch.setattr(ratelimit, "_MAX_TRACKED_IDENTITIES", 50)
    monkeypatch.setattr(ratelimit, "_CLEANUP_EVERY_CALLS", 10)
    ratelimit.clear_rate_limits()
    for i in range(500):
        ratelimit.rate_allow(f"attacker-{i}", limit=5)
    assert len(ratelimit._store) <= 50
    assert len(ratelimit._locks) == 64
    ratelimit.clear_rate_limits()


# ------------------------------------------------------------- admin login


def test_admin_login_401_uniforme_y_rate_limit(env, monkeypatch):
    client, TestSession = env
    _register(client, "buscador@example.com", role="buscador")
    _staff_login(client, TestSession, "jefe@example.com")

    r1 = client.post("/api/admin/login", json={"email": "noexiste@example.com", "password": "clave-segura-123"})
    r2 = client.post("/api/admin/login", json={"email": "buscador@example.com", "password": "clave-segura-123"})
    r3 = client.post("/api/admin/login", json={"email": "jefe@example.com", "password": "incorrecta"})
    assert r1.status_code == r2.status_code == r3.status_code == 401
    assert r1.json()["detail"] == r2.json()["detail"] == r3.json()["detail"]

    ok = client.post("/api/admin/login", json={"email": "jefe@example.com", "password": "clave-segura-123"})
    assert ok.status_code == 200
    assert ok.json()["user"]["is_staff"] is True

    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    monkeypatch.setattr(get_settings(), "rate_limit_admin_login_per_minute", 2)
    ratelimit.clear_rate_limits()
    codes = [
        client.post(
            "/api/admin/login",
            json={"email": "jefe@example.com", "password": "incorrecta"},
        ).status_code
        for _ in range(5)
    ]
    # Se aplican dos límites (por IP=2 y por IP+email=1): nunca pasa del segundo intento.
    assert codes[0] == 401
    assert 429 in codes
    assert codes[-1] == 429


# ------------------------------------------------------------- admin usuarios


def test_admin_update_user_protege_autobaneo_y_cuentas_privilegiadas(env, monkeypatch):
    client, TestSession = env
    admin_token, admin_id = _staff_login(client, TestSession, "admin1@example.com")
    other_admin_token = _register(client, "admin2@example.com")
    other_admin_id = _promote(TestSession, "admin2@example.com", True)
    inst_token = _register(client, "institucional@example.com")
    inst_id = _promote(TestSession, "institucional@example.com", True)
    monkeypatch.setattr(get_settings(), "institutional_email", "institucional@example.com")

    # Auto-desactivación y auto-quitarse staff → 400.
    assert client.patch(f"/api/admin/users/{admin_id}", json={"is_active": False}, headers=_auth(admin_token)).status_code == 400
    assert client.patch(f"/api/admin/users/{admin_id}", json={"is_staff": False}, headers=_auth(admin_token)).status_code == 400

    # Institucional no se puede desactivar ni quitar staff ni borrar.
    assert client.patch(f"/api/admin/users/{inst_id}", json={"is_active": False}, headers=_auth(admin_token)).status_code == 400
    assert client.patch(f"/api/admin/users/{inst_id}", json={"is_staff": False}, headers=_auth(admin_token)).status_code == 400
    assert client.delete(f"/api/admin/users/{inst_id}", headers=_auth(admin_token)).status_code == 403

    # Otro admin no se puede desactivar, quitar staff ni borrar ni resetear clave.
    assert client.patch(f"/api/admin/users/{other_admin_id}", json={"is_active": False}, headers=_auth(admin_token)).status_code == 403
    assert client.patch(f"/api/admin/users/{other_admin_id}", json={"is_staff": False}, headers=_auth(admin_token)).status_code == 403
    assert client.delete(f"/api/admin/users/{other_admin_id}", headers=_auth(admin_token)).status_code == 403
    assert (
        client.post(
            f"/api/admin/users/{other_admin_id}/reset-password",
            json={"new_password": "otra-clave-1234"},
            headers=_auth(admin_token),
        ).status_code
        == 403
    )

    # Control positivo: un usuario común sí puede ser desactivado o reseteado por un admin.
    normal_token = _register(client, "comun@example.com", role="buscador")
    normal_id = client.get("/auth/me", headers=_auth(normal_token)).json()["id"]
    ok = client.patch(f"/api/admin/users/{normal_id}", json={"is_active": False}, headers=_auth(admin_token))
    assert ok.status_code == 200
    assert ok.json()["is_active"] is False

    ok_reset = client.post(
        f"/api/admin/users/{normal_id}/reset-password",
        json={"new_password": "nueva-clave-456"},
        headers=_auth(admin_token),
    )
    assert ok_reset.status_code == 200
    client.patch(f"/api/admin/users/{normal_id}", json={"is_active": True}, headers=_auth(admin_token))
    login_new = client.post(
        "/auth/login", json={"email": "comun@example.com", "password": "nueva-clave-456"}
    )
    assert login_new.status_code == 200
    assert other_admin_token  # token de registro emitido correctamente


def test_admin_list_users_es_solo_lectura(env):
    client, TestSession = env
    admin_token, _ = _staff_login(client, TestSession)
    _register(client, "normal@example.com")

    db = TestSession()
    try:
        u = db.query(User).filter(User.email == "normal@example.com").one()
        u.email = "email-sin-arroba"  # dato legacy que rompe EmailStr
        db.commit()
        uid = u.id
    finally:
        db.close()

    resp = client.get("/api/admin/users?limit=50", headers=_auth(admin_token))
    assert resp.status_code == 200, resp.text
    assert resp.json()["total"] >= 2

    # Verifica que el GET no reescribió ni commiteó nada en la base.
    db = TestSession()
    try:
        assert db.get(User, uid).email == "email-sin-arroba"
    finally:
        db.close()


def test_admin_delete_user_atomico_sin_renombrar_email(env):
    client, TestSession = env
    admin_token, _ = _staff_login(client, TestSession)
    victim_token = _register(client, "victima@example.com")
    peer_token = _register(client, "tercero@example.com", role="buscador")
    phone_owner_token = _register(client, "vecino@example.com", phone="3782112233")

    victim_prop = _make_prop(client, victim_token, "Casa de la victima")
    victim_prop_id = victim_prop["id"]
    peer_prop = _make_prop(client, phone_owner_token, "Casa del vecino que no se toca")
    peer_prop_id = peer_prop["id"]

    # El tercero consulta sobre la casa de la víctima y ambos responden.
    r = client.post("/inquiries", json={"property_id": victim_prop_id, "message": "Hola, sigue disponible?"}, headers=_auth(peer_token))
    assert r.status_code == 201, r.text
    iq1 = r.json()["id"]
    assert client.post(f"/inquiries/{iq1}/replies", json={"message": "Sí, disponible"}, headers=_auth(victim_token)).status_code == 201

    # La víctima inició un hilo en la casa del vecino y el vecino le respondió.
    r2 = client.post("/inquiries", json={"property_id": peer_prop_id, "message": "Me interesa tu casa"}, headers=_auth(victim_token))
    assert r2.status_code == 201, r2.text
    iq2 = r2.json()["id"]
    assert client.post(f"/inquiries/{iq2}/replies", json={"message": "Gracias por escribir"}, headers=_auth(phone_owner_token)).status_code == 201

    # Reportes cruzados y pagos.
    assert client.post("/reports", json={"property_id": victim_prop_id, "reason": "spam"}, headers=_auth(peer_token)).status_code == 201
    assert client.post("/reports", json={"property_id": peer_prop_id, "reason": "spam"}, headers=_auth(victim_token)).status_code == 201

    # Foto real para comprobar limpieza de storage post-commit.
    up = client.post(
        f"/properties/{victim_prop_id}/images",
        files={"file": ("casa.jpg", _jpeg_bytes(), "image/jpeg")},
        headers=_auth(victim_token),
    )
    assert up.status_code == 201, up.text
    upload_path = Path(get_settings().upload_dir) / up.json()["url"].removeprefix("/uploads/")
    assert upload_path.exists()

    db = TestSession()
    try:
        victim = db.query(User).filter(User.email == "victima@example.com").one()
        victim_id = victim.id
        peer = db.query(User).filter(User.email == "tercero@example.com").one()
        # Pago del tercero asociado a la propiedad de la víctima (debe conservarse con property_id NULL).
        p_peer = Payment(
            kind=PaymentKind.FEATURED,
            status=PaymentStatus.APPROVED,
            amount=Decimal("50000"),
            reference="TRF-PEER01",
            payer_id=peer.id,
            property_id=victim_prop_id,
        )
        # Pago de la víctima (payer_id = víctima, property_id = NULL).
        p_victim = Payment(
            kind=PaymentKind.FEATURED,
            status=PaymentStatus.PENDING,
            amount=Decimal("50000"),
            reference="TRF-VICT01",
            payer_id=victim_id,
            property_id=None,
        )
        db.add_all([p_peer, p_victim])
        db.commit()
        p_peer_id = p_peer.id
        p_victim_id = p_victim.id
    finally:
        db.close()

    # No puede borrarse a sí mismo.
    assert client.delete(f"/api/admin/users/{victim_id}", headers=_auth(victim_token)).status_code in (403, 400)
    admin_me_id = client.get("/auth/me", headers=_auth(admin_token)).json()["id"]
    assert client.delete(f"/api/admin/users/{admin_me_id}", headers=_auth(admin_token)).status_code == 400

    # Borrado real → 204.
    resp = client.delete(f"/api/admin/users/{victim_id}", headers=_auth(admin_token))
    assert resp.status_code == 204, resp.text

    db = TestSession()
    try:
        assert db.get(User, victim_id) is None
        assert db.get(Property, victim_prop_id) is None
        assert db.get(Property, peer_prop_id) is not None
        assert db.scalars(select(InquiryReply)).all() == []  # ni iq1 (de la casa) ni iq2 (iniciado por víctima)
        assert db.scalars(select(Inquiry)).all() == []
        assert db.scalars(select(Report)).all() == []
        assert db.scalars(select(PropertyImage)).all() == []

        # Pago del tercero sobrevive con property_id NULL; el pago de la víctima se borra.
        assert db.get(Payment, p_victim_id) is None
        surviving = db.get(Payment, p_peer_id)
        assert surviving is not None
        assert surviving.property_id is None
        assert surviving.reference == "TRF-PEER01"
    finally:
        db.close()

    assert not upload_path.exists()

    # No hubo renombrado de email: el email queda libre para volver a registrarse.
    re_reg = client.post(
        "/auth/register",
        json={
            "email": "victima@example.com",
            "password": "clave-segura-123",
            "first_name": "Otra",
            "last_name": "Persona",
            "role": "buscador",
            "phone": "3782998877",
        },
    )
    assert re_reg.status_code == 201, re_reg.text


def test_borrar_publicacion_conserva_pagos_y_hace_rollback_si_falla(env):
    client, TestSession = env
    token = _register(client, "ownerpago@example.com")
    prop = _make_prop(client, token)
    pid = prop["id"]

    r = client.post(
        "/payments",
        json={"kind": "destacado", "reference": "TRF-900001", "property_id": pid},
        headers=_auth(token),
    )
    assert r.status_code == 201, r.text

    # 1) Si la transacción falla en el commit, NO queda nada borrado a medias ni pagos desvinculados.
    db = TestSession()
    original_commit = Session.commit

    def failing_commit(self):
        # Ejecutar un SELECT acá dispararía autoflush (haciendo flush prematuro).
        # Simulamos que falla el COMMIT en sí (p. ej. caída de red con Postgres).
        raise RuntimeError("fallo simulado de commit")

    Session.commit = failing_commit
    try:
        svc = PropertyService(db)
        p = svc._get_or_404(pid)
        with pytest.raises(RuntimeError):
            svc._delete_property_atomic(p)
    finally:
        Session.commit = original_commit
        db.rollback()
        db.close()

    db = TestSession()
    try:
        assert db.get(Property, pid) is not None
        pay = db.scalars(select(Payment)).one()
        assert pay.property_id == pid  # la desvinculación también se revirtió con el rollback
    finally:
        db.close()

    # 2) Borrado real: desaparece la publicación pero el pago queda con property_id NULL.
    assert client.delete(f"/properties/{pid}", headers=_auth(token)).status_code == 204
    db = TestSession()
    try:
        assert db.get(Property, pid) is None
        pays = db.scalars(select(Payment)).all()
        assert len(pays) == 1
        assert pays[0].property_id is None
        assert pays[0].reference == "TRF-900001"
    finally:
        db.close()


# ------------------------------------------------------------- fotos y privacidad


def test_max_images_per_property_y_limpieza_de_huerfano_si_falla_commit(env, monkeypatch):
    client, TestSession = env
    token = _register(client, "fotos@example.com")
    prop = _make_prop(client, token)
    pid = prop["id"]
    monkeypatch.setattr(get_settings(), "max_images_per_property", 2)

    for i in range(2):
        buf = BytesIO()
        Image.new("RGB", (20 + i, 20), (30, 120, 200)).save(buf, format="JPEG")
        r = client.post(
            f"/properties/{pid}/images",
            files={"file": (f"real{i}.jpg", buf.getvalue(), "image/jpeg")},
            headers=_auth(token),
        )
        assert r.status_code == 201, r.text

    # Tercera imagen supera el tope configurado (2) → 400 en español.
    buf = BytesIO()
    Image.new("RGB", (25, 20), (10, 20, 30)).save(buf, format="JPEG")
    r3 = client.post(
        f"/properties/{pid}/images",
        files={"file": ("tercera.jpg", buf.getvalue(), "image/jpeg")},
        headers=_auth(token),
    )
    assert r3.status_code == 400
    assert "2 fotos" in r3.json()["detail"]

    # Si falla el commit al subir imagen, el archivo guardado en storage se elimina (sin huérfanos).
    import io

    monkeypatch.setattr(get_settings(), "max_images_per_property", 5)
    db = TestSession()
    try:
        user = db.query(User).filter(User.email == "fotos@example.com").one()
        svc = PropertyService(db)
        fake_file = UploadFile(
            filename="huerfana.jpg",
            file=io.BytesIO(_jpeg_bytes()),
            headers=Headers({"content-type": "image/jpeg"}),
        )
        monkeypatch.setattr(db, "commit", lambda: (_ for _ in ()).throw(RuntimeError("commit caido")))
        with pytest.raises(RuntimeError):
            svc.add_image(user, pid, fake_file)
    finally:
        db.rollback()
        db.close()

    # Solo deben quedar las 2 imágenes originales en disco (la huérfana fue eliminada).
    # Cada imagen guardada genera archivo principal + miniatura webp.
    files = list((Path(get_settings().upload_dir) / str(pid)).iterdir())
    assert len(files) == 4


def test_privacidad_institucional_en_consultas_y_publicaciones(env, monkeypatch):
    client, TestSession = env
    monkeypatch.setattr(get_settings(), "institutional_email", "institucional@example.com")
    inst_token = _register(client, "institucional@example.com", phone="3794000001")
    seeker_token = _register(client, "interesado@example.com", role="buscador")

    prop = _make_prop(client, inst_token, "Inmueble publicado por institucional")
    pid = prop["id"]

    # Detalle público logueado: no expone email ni teléfono personales de la institucional.
    detail = client.get(f"/properties/{pid}", headers=_auth(seeker_token))
    assert detail.status_code == 200
    assert detail.json()["contact"]["email"] is None
    assert detail.json()["contact"]["phone"] is None

    r = client.post(
        "/inquiries",
        json={"property_id": pid, "message": "Consulto por el inmueble publicado"},
        headers=_auth(seeker_token),
    )
    assert r.status_code == 201, r.text

    # El interesado en /inquiries/sent NO recibe email ni teléfono personales de la institucional.
    sent = client.get("/inquiries/sent", headers=_auth(seeker_token)).json()
    assert sent["total"] == 1
    assert sent["items"][0]["recipient_email"] is None
    assert sent["items"][0]["recipient_phone"] is None

    # Cuando la cuenta institucional escribe como interesada, en /inquiries/inbox
    # del dueño tampoco se exponen su email ni teléfono personales.
    ext_token = _register(client, "duenioexterno@example.com", phone="3782119988")
    ext_prop = _make_prop(client, ext_token, "Casa del dueño externo")
    r2 = client.post(
        "/inquiries",
        json={"property_id": ext_prop["id"], "message": "Consulta institucional"},
        headers=_auth(inst_token),
    )
    assert r2.status_code == 201, r2.text
    inbox = client.get("/inquiries/inbox", headers=_auth(ext_token)).json()
    assert inbox["total"] == 1
    assert inbox["items"][0]["sender_email"] is None
    assert inbox["items"][0]["sender_phone"] is None

    # Control: el interesado normal sí conserva sus datos visibles en inbox.
    r3 = client.post(
        "/inquiries",
        json={"property_id": ext_prop["id"], "message": "Consulta normal de buscador"},
        headers=_auth(seeker_token),
    )
    assert r3.status_code == 201, r3.text
    inbox2 = client.get("/inquiries/inbox", headers=_auth(ext_token)).json()
    emails = [i["sender_email"] for i in inbox2["items"]]
    assert "interesado@example.com" in emails
    assert "institucional@example.com" not in emails
