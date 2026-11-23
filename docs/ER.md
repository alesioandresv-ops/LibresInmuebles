# LibreInmuebles — Diagrama Entidad-Relación

Plataforma P2P "Dueño Directo" para Paso de los Libres, Corrientes.

## Relaciones

```
User (propietario)  1 ── ∞ Property (owner_id)
Property            1 ── ∞ PropertyImage  (property_id)
Property            1 ── ∞ Report         (property_id)  ∞ ── 1 User (reporter_id)
Property            1 ── ∞ Inquiry        (property_id)  ∞ ── 1 User (sender_id)
Property            1 ── ∞ Payment         (property_id)  ∞ ── 1 User (payer_id)
Inquiry             1 ── ∞ InquiryReply   (inquiry_id)   ∞ ── 1 User (sender_id)
```

## Modelo

| Modelo | Campos | Índices |
|---|---|---|
| **User** | id, email (únic), password_hash, first_name, last_name, **phone (obligatorio)**, whatsapp?, role (propietario/buscador), **declaration_titular** (declaración jurada anti-agencia), **has_title_or_authorization** (declaración sí/no de título o autorización; sin archivos), is_active, created_at, updated_at | email (unique) |
| **Property** | id, owner_id FK, operation_type (alquiler_permanente/alquiler_temporal/venta), property_type (casa/departamento/terreno/salon_comercial), status (disponible/en_negociacion/finalizada/vendida/alquilada), title, description, price, currency (ARS/USD), monthly_fees?, bedrooms?, bathrooms?, surface_m2?, neighborhood, address, latitude?/longitude?, **has_water/has_electricity/has_sewage/has_gas/has_internet** (bool), contact_whatsapp?, allow_whatsapp, owner_name?, **review_status** (pendiente/aprobada/rechazada), review_note?, **featured_until?**, **publication_paid** (solo histórico: hoy publicar es gratis), created_at, updated_at | owner_id, neighborhood, price, **(status, operation_type, property_type)** |
| **PropertyImage** | id, property_id FK, url, orden, is_primary, **sha256?** (hash del archivo para detectar fotos duplicadas) | property_id, sha256 |
| **Report** | id, property_id FK, reporter_id FK, reason (spam/intermediario_real/datos_falsos/duplicada/otro), details?, status (pendiente/revisado/rechazado), created_at | property_id, status |
| **Inquiry** | id, property_id FK, sender_id FK, message, is_read, created_at | property_id, sender_id |
| **InquiryReply** | id, inquiry_id FK, sender_id FK, message, created_at | inquiry_id, sender_id |
| **Payment** | id, kind (publicacion/destacado), status (pendiente/aprobado/rechazado), amount, reference, paid_at?, payer_id FK, property_id? FK, reviewed_by_id? FK, reviewed_at?, review_note?, created_at | status, payer_id, property_id, **(property_id, kind)** |

## Decisiones de diseño

- **Servicios como columnas booleanas** en `Property` (no tabla intermedia): el requisito es "presencia de servicios clave" y simplifica el filtrado SQL (ej. `WHERE has_water = true`).
- **Enums con `values_callable`** para persistir valores legibles (`venta`, `casa`, …) en la BD en lugar de nombres técnicos.
- **`declaration_titular` obligatorio** en `User`: declaración jurada de titular/poseedor directo exigida por el dominio anti-agencia.
- **Teléfono obligatorio** en `User` y **bloqueo de números de inmobiliarias locales** (normalizados en `app/core/phones.py`, lista en `Settings.blocked_phone_numbers_set`): se aplica al registrarse y al cargar un WhatsApp de contacto.
- **`has_title_or_authorization`**: pregunta sí/no al registrarse como dueño (y al activar el perfil). No se pide subir el título ni la autorización; si la respuesta es "no", no se puede publicar.
- **Límite de 3 publicaciones vigentes por cuenta** (`Settings.max_active_properties`): no cuenta las rechazadas ni las finalizadas/vendidas/alquiladas; staff y cuenta institucional quedan exentos.
- **Anti-duplicados**: título repetido del mismo dueño, WhatsApp repetido en otra publicación vigente de otro dueño y `PropertyImage.sha256` repetido en otra publicación vigente.
- **Publicación gratis**: `publication_paid` y los `Payment` con `kind=publicacion` quedan como **registro histórico** (ya reembolsados, sin créditos); el único concepto payable vigente es el destacado (`featured_until`). Rechazar una publicación ya no devuelve créditos ni modifica pagos.
- **Soft estados** en `Property.status` (disponible → en_negociacion → finalizada) y `Report.status` para moderación comunitaria.
- **Lat/lng opcionales**: alimentan el "mapa aproximado" del detalle sin exigir geocodificación al publicar.
- **`allow_whatsapp`**: el botón de WhatsApp solo se muestra si el propietario lo habilitó y el visitante está autenticado (control anti-scraping).
- **`ondelete=CASCADE`** en Property→images/reports/inquiries y User→properties: integridad referencial servida por la BD.
- **Índice compuesto** en `(status, operation_type, property_type)` cubre el filtro combinado del motor de búsqueda sin N+1.
- Barreras `CheckConstraint`: precios/no-negatividad, títulos mínimos → validación a nivel de BD además de Pydantic.

## Carga de relaciones (implementado)

El feed y el detalle usan `selectinload()`/`joinedload()` sobre `images` (solo `is_primary` en tarjetas), `owner` y `replies` para evitar consultas N+1. Las opciones se definen en los repositorios por entidad (p. ej. `_REPLIES_OPTION` en `inquiry_repository.py`): mezclar estrategias de carga en una misma consulta produce el error `Loader strategies conflict`.