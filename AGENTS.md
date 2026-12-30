# AGENTS.md — LibreInmuebles

Guía operativa para agentes que trabajen en este repositorio. Toda la información fue verificada contra el código, los scripts y el estado de producción vigente.

> **Bitácora del proceso**: cada cambio o mejora relevante se documenta en `docs/PROCESO.md` (entrada con fecha + actualización de estado/decisiones). Mantenerla siempre al día antes de commitear.

## Visión general

Monorepo pequeño con dos aplicaciones independientes:

- `backend/` — API FastAPI + SQLAlchemy 2 + Alembic + pydantic-settings (Python 3.13.7, venv en `backend/.venv`).
- `frontend/` — React 19 + Vite 8 + Tailwind v4 (plugin de Vite) + Vitest.

Producción (stack 100 % gratis, desplegado y en funcionamiento): Render (API) + Supabase (Postgres vía pooler + Storage) + Vercel (SPA). El `push` a `main` dispara el auto-deploy de ambos.

Documentación de referencia: `plan.md` (historial de fases y decisiones), `docs/ER.md` (modelo de datos), `backend/.env.example.prod` (configuración de producción documentada).

## Comandos

Entorno Windows PowerShell 5.1: **no usar `&&`**; encadenar con `;` o `if ($?) { ... }`. Los comandos de Python deben ejecutarse **siempre desde `backend/`** (la carga de `backend/.env` y la resolución de rutas SQLite relativas dependen del directorio de trabajo).

```powershell
# Backend — servidor de desarrollo (uvicorn + reload en http://127.0.0.1:8000)
cd backend; .\.venv\Scripts\python main.py

# Frontend — dev desde la raíz (proxy Vite a :8000, UI en http://localhost:5173)
npm run dev

# Tests backend (SQLite temporal; en máquinas lentas la suite completa puede tardar >10 min)
cd backend; .\.venv\Scripts\python -m pytest tests -q

# Un archivo de tests puntual
cd backend; .\.venv\Scripts\python -m pytest tests/test_communication.py -q

# Tests frontend (Vitest) y build de producción
cd frontend; npm test
cd frontend; npm run build

# Panel admin separado (admin-panel/) -> compila a backend/app/admin_dist (versionado en git)
cd admin-panel; npm run build

# Migraciones (la URL sale de backend/.env vía app.core.config, no de alembic.ini)
cd backend; .\.venv\Scripts\python -m alembic upgrade head

# Borrado destructivo de usuarios/publicaciones (local o prod según DATABASE_URL)
cd backend; .\.venv\Scripts\python -m app.scripts.wipe_data --yes
cd backend; .\.venv\Scripts\python -m app.scripts.wipe_data --yes --keep-staff

# Smoke contra producción (necesita UTF-8 para la salida en consola de Windows)
$env:PYTHONUTF8="1"; $env:SMOKE_API_URL="https://libreinmuebles-api.onrender.com"; `
  .\.venv\Scripts\python -m app.scripts.smoke_prod
```

**Verificación mínima antes de cada commit/push**: `pytest` (backend) → `npm test` (frontend) → `npm run build`.

## Operación y despliegue (gotchas)

- `backend/.env` está en `.gitignore`. Plantillas: `.env.example` (desarrollo) y `.env.example.prod` (producción). En producción `SECRET_KEY` debe tener ≥32 caracteres; `config.py` lanza `ValueError` si no.
- **Base de datos de producción**: usar siempre el **session pooler** de Supabase (`aws-0-<region>.pooler.supabase.com:5432`). El host directo `db.<ref>.supabase.co` es **IPv6-only e inalcanzable desde Render** (`config.py` lo detecta y lo advierte en el log). La app normaliza sola `postgresql://` → `postgresql+psycopg://`.
- **Migraciones en segundo plano**: el `startCommand` (`render.yaml` y `Procfile`) es **solo `uvicorn`** — nunca `alembic upgrade head && uvicorn` (si Supabase está pausado o reanudándose, el proceso no abre `$PORT` y Render mata el deploy). Al arrancar, `lifespan` lanza `start_background_migrations()` (`core/migrations.py`): thread daemon con `pg_try_advisory_lock` (clave `730194825631`) y reintentos con backoff ante errores de conexión. `DB_AUTO_MIGRATE=true` por defecto (`false` forzado en `tests/conftest.py`). Para correrlas a mano en local: `python -m alembic upgrade head`. **Nunca crear o modificar tablas manualmente en producción**.
- **Healthchecks y keep-alive (crítico para evitar pausas)**:
  - `/health` (alias de liveness) es liviano y **no toca la base**: lo usa `healthCheckPath` de Render y UptimeRobot. Un monitor pingueando solo `/health` mantiene despierto a Render pero **NO impide que Supabase Free pause el proyecto por 7 días de inactividad en Postgres** (causa raíz de la caída del 30/12/2026).
  - `/health/db` (alias `/ready`) ejecuta `SELECT id FROM properties LIMIT 1` real: mantiene activo Supabase y además despierta Render. Devuelve 200 si BD y migraciones están OK, o 503 con `Retry-After` (`15` si falla la BD, `30` si migraciones en error) sin filtrar detalles internos. Rate limit: 120 req/min por IP.
  - **Keep-alive programado**: `.github/workflows/keep-alive.yml` (GitHub Actions) pinguea `/health/db` cada 10 min **solo 07:00–00:59 hora Argentina** (cron `*/10 10-23,0-3 * * *`, ~18 h/día ≈ **540 h/mes**) para compartir el pool Free de **750 h/mes de Render** con otros servicios del usuario (p. ej. `Tempus`). Tiene `workflow_dispatch` para pruebas manuales.
  - **Trade-offs del keep-alive**: (1) GitHub **deshabilita workflows programados tras 60 días sin actividad** en el repo (se reactivan con cualquier push o *Run workflow* manual) y puede retrasar crons algunos minutos; (2) **UptimeRobot 24/7 anula la ventana de descanso**: si sigue pingueando cada 5 min de madrugada, Render nunca duerme y consume ~720 h/mes (riesgo de agotar las 750 h compartidas). Conviene pausar UptimeRobot nocturno o ajustarlo a horario diurno. Requiere scope OAuth `workflow` en git/gh para pushear archivos `.github/workflows/*`.
- **Pool y timeouts de Postgres**: `core/database.py` configura `connect_timeout` (10 s), `statement_timeout` (30 s), `lock_timeout` (10 s), `idle_in_transaction_session_timeout` (60 s), pool con `pool_pre_ping=True`, `pool_size=5`, `max_overflow=5`, `pool_timeout=20`, `pool_recycle=300`. Nunca `db.<ref>.supabase.co` (IPv6-only); siempre el **session pooler**.
- **Fotos**: en producción se almacenan en Supabase Storage (bucket público `properties`, configurado con `SUPABASE_PROJECT_URL` + `SUPABASE_SERVICE_ROLE_KEY`; bootstrap inicial con `python -m app.scripts.setup_storage_bucket`). Sin esas variables, `storage_service.py` cae silenciosamente al filesystem local `/uploads`, que en Render es **efímero** (se pierde al redeploy). Desarrollo y tests no requieren configuración de storage. Errores de red de Supabase Storage lanzan `StorageApiError` → **503 en español** con `Retry-After: 15` (no 500). Tope por publicación: `MAX_IMAGES_PER_PROPERTY` (default **12**, validado en backend y UI).
- **Cold start de Render Free**: la instancia duerme tras ~15 min sin tráfico y la primera solicitud tarda 40-60 s. **No es un bug de código.** El frontend usa timeout de **75 s** y reintenta **solo GET** (1 vez) ante timeouts, errores de red o 502/503/504 (nunca reintenta POST/PUT/DELETE para no duplicar operaciones). Ante un error no-401 verificando el token guardado, `AuthContext` **no cierra la sesión**: expone `sessionError` + `retrySession` y `Protected.jsx` muestra tarjeta de "Reintentar".
- **Correo transaccional**: en producción se usa la **API HTTPS de Brevo** (`BREVO_API_KEY` en Render → Environment) porque Render Free bloquea el tráfico saliente a los puertos SMTP `25/465/587`. El host relay correcto es `smtp-relay.brevo.com` (el fallback SMTP es solo para desarrollo local) y `SMTP_FROM` debe ser un remitente verificado en Brevo. Cargar también `FRONTEND_URL` para los links de reset. `render.yaml` **no** define secretos: Render preserva las variables manuales aunque no figuren en el Blueprint. Sin `BREVO_API_KEY` ni `SMTP_HOST`, el correo solo se loguea (`[EMAIL DEV]`). **Nunca** pegar claves en `.env.example*` ni en el repo.
- La consola de Windows usa cp1252: los scripts con emojis/Unicode (p. ej. `smoke_prod.py`) fallan con `UnicodeEncodeError` si no se define `PYTHONUTF8=1`.

## Arquitectura y convenciones

- **Backend** (`backend/app/`): `api/routes/` (endpoints) → `services/` (lógica) → `repositories/` (consultas) → `models/` (SQLAlchemy); `schemas/` (Pydantic); `scripts/` (utilidades de una sola vez: `make_staff`, `setup_storage_bucket`, `smoke_prod`); `core/` (config, database, security).
- **Autenticación**: JWT en `core/security.py`; dependencias de rol en `api/deps.py` (403 si está autenticado sin el rol requerido, 401 si es anónimo). Otorgar rol de staff con `python -m app.scripts.make_staff <email>`. Login con `verify_password_constant_time` (bcrypt dummy incluso si el email no existe) para evitar enumeración por timing. Rate limiting (`api/ratelimit.py`, `RATE_LIMIT_ENABLED=true` por defecto) es en memoria con **tope de 10 000 identidades** y 64 locks striped (no crece sin límite ante IPs rotativas); en tests está desactivado y `conftest.py` llama a `clear_rate_limits()`.
- **Panel `/api/admin`** (`routes/admin_panel.py`): login con 401 uniforme ("Email o contraseña incorrectos.") y rate limit propio (`RATE_LIMIT_ADMIN_LOGIN_PER_MINUTE=8`). Protecciones: nadie puede desactivarse/quitarse staff/borrarse a sí mismo; la cuenta institucional (`INSTITUTIONAL_EMAIL`) y las cuentas staff están protegidas frente a baja/reset por otros admins. `list_users` es solo lectura (no persiste normalizaciones de email). `delete_user` y `PropertyService._delete_property_atomic` hacen **una sola transacción** y **conservan los pagos de terceros** desvinculándolos (`property_id=NULL` antes del `DELETE` — la FK tiene `ondelete="CASCADE"`), sin renombrar emails ni fallback destructivo; los archivos de storage se borran **después** del commit (best-effort) y en `add_image` un fallo de commit limpia el objeto recién subido.
- **Privacidad institucional**: el email/teléfono de la cuenta `INSTITUTIONAL_EMAIL` nunca se exponen en detalle público (`contact`), ni en `/inquiries/sent` (`recipient_email`/`recipient_phone`) ni en `/inquiries/inbox` (`sender_email`/`sender_phone`).
- **SQLAlchemy**: al agregar relaciones que consuman endpoints de listado, cargarlas con `selectinload` definido en opciones del repositorio por entidad (ver `_REPLIES_OPTION` en `inquiry_repository.py`). Mezclar estrategias de carga por consulta rompe con el error "Loader strategies conflict".
- **Catálogos duplicados**: los enums viven en `models/enums.py` (backend) y su réplica en `src/constants.js` (frontend). Cualquier cambio de catálogo debe actualizar ambos.
- **Frontend, capa API** (`src/api/`): `client.js` expone `apiFetch` (token en `localStorage`, timeout **75 s** vía `AbortController`, **1 reintento solo para GET** en red/timeout/502/503/504 con `retries`/`retryDelayMs` configurables, 401 → cierre de sesión + evento `auth:unauthorized`, mensajes en español para red y 502/503/504) y `assetUrl()` para imágenes y descargas (`legal.js` `templateDownloadUrl` usa `assetUrl` para no caer en el rewrite SPA de Vercel). El panel admin separado (`admin-panel/`) tiene su propio `src/api/client.js` (mismas reglas, evento `admin:unauthorized`) e hidrata `user` vía `GET /auth/me` al recargar.
- **Mensajes en vivo**: la página `/mensajes` refresca con polling silencioso cada 10 s que **no** cierra el hilo abierto ni borra borradores. No sustituirlo por recargas completas de la lista.
- **Política Dueño Directo**: teléfono obligatorio, bloqueo de números de inmobiliarias, declaración sí/no de título o autorización **sin documentos**, máximo 3 publicaciones vigentes por cuenta y rechazo de duplicados por título, WhatsApp y hash SHA-256 de foto. **Publicar es gratis**; solo el destacado es pago. Los `Payment(kind=publicacion)` son registro histórico (ya reembolsados): no se crean créditos ni se devuelven al rechazar una publicación.
- **Tests**: backend usa la fixture `db_session` (SQLite en memoria) de `tests/conftest.py`; nunca correr los tests contra producción. Frontend coloca `*.test.js(x)` junto al fuente; la configuración de Vitest está en `vite.config.js` (happy-dom, setup en `src/test/setup.js`).
- **Estilo**: commits convencionales (`feat:`, `fix:`, `chore:`, `docs:`); textos de UI en español; dependencias con versiones fijadas exactas en `requirements*.txt`.