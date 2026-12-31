# Proceso de desarrollo — LibreInmuebles

> Bitácora viva del proyecto "Dueño Directo" (Paso de los Libres, Corrientes).
> Documenta **todo** el proceso: decisiones, iteraciones, correcciones y mejoras, en orden cronológico.

---

## Cómo mantener este documento

Regla de oro: **cada cambio relevante en el código o en la dirección del proyecto se anota acá.**

1. Agregá una entrada nueva al final de **Bitácora del proceso** (con fecha y título).
2. Si algo cambia (tests, deploy, decisiones), actualizá **Estado actual** y/o **Decisiones**.
3. No se borra histórico: siempre se **agrega** (las correcciones se narran dentro de la entrada que corresponda).

La guía técnica de referencia (arquitectura, comandos, gotchas de deploy) vive en `AGENTS.md`; `plan.md` conserva el plan de fases original. Este documento es la **memoria del proceso**.

---

## Estado actual del proyecto

- **Producción**: API en `https://libreinmuebles-api.onrender.com` (Render Free) · SPA en `https://libres-inmuebles.vercel.app` (Vercel) · Postgres + Storage en Supabase.
- **Repo**: monorepo `backend/` (FastAPI + SQLAlchemy 2 + Alembic) y `frontend/` (React 19 + Vite + Tailwind v4 + Vitest). Rama `main`.
- **Último estado verificado** (30/12/2026): producción restablecida tras pausa de Supabase Free (reanudado manualmente) y blindaje de arranque/keep-alive desplegado. Detalle completo en la entrada del 30/12/2026 al final de la bitácora.
- **Estado previo** (05/12/2026): **141 tests backend verdes** · publicación inmediata dentro del límite de 3 (revisión manual solo al exceder, anti-spam) · publicación gratuita + control anti-inmobiliaria vigentes · Brevo API HTTPS cargado en Render.
- **Estado previo** (23/11/2026): 137 tests backend · 53 frontend · `npm run build` OK · `alembic upgrade head` hasta `d5e6f7a8b9c0`.
- **Estados vendida/alquilada** (07/11/2026): nueva sesión — ver entrada al final de la bitácora.
- **Páginas legales** (14/10/2026): `/terminos` y `/privacidad` publicadas con los datos del titular cargados (ver sesión 7).
- **Commits en curso (25/09/2026)**: el usuario **aprobó** el rediseño y pidió commits separados. `constants.js` fusiona el helper `operationPeriod` (rediseño) con el catálogo de barrios, así que el reparto pragmático es: (1) `feat: rediseño visual LibreInmuebles 2.0` (incluye catálogo + `NeighborhoodPicker`, que nacieron junto al rediseño), (2) `feat: SEO básico (robots, sitemap, JSON-LD)`, (3) `docs: bitácora, AGENTS y README`. Objetivo: cada commit **compila y pasa tests**.
- **Servidores de dev** (si están levantados): API en `http://localhost:8000`, frontend en `http://localhost:5173`. Recordar **Ctrl+F5** tras cambios estáticos (cache del navegador).

---

## Bitácora del proceso

### 1. Fundación del MVP (fases 1-7 de `plan.md`)

Construcción completa del MVP por pasos: arquitectura de BD y modelos → backend core (auth JWT, bcrypt) → API REST de propiedades y búsqueda → frontend React (arquitectura, estilos, estado) → componentes UI principales → módulos de contacto y comunidad (inquilinos/respuestas, reportes) → herramientas legales.

Cierre con **49 tests backend** y smoke de navegador completo por proxy Vite → :8000.

### 2. Refuerzo post-lanzamiento y push a producción (fases 0-6 de `plan.md`)

Hardening y despliegue del stack 100 % gratuito (Render + Supabase + Vercel):

- **Hardening**: `SECRET_KEY` ≥32 chars en prod, validación de imágenes real (Pillow), rate-limit, reportes únicos, normalización de schemas, fix de un bug real (PNG con checksum corrupto → 400 en vez de 500).
- **Moderación con roles staff** (`make_staff`), **Mis publicaciones + edición**, **emails + reset de contraseña**, **tests Vitest**.
- **Fotos durables en Supabase Storage** (el disco efímero de Render perdía las fotos), **chat de respuestas in-app** (tabla `inquiry_replies`), **UX de cold start** (timeout 40s + Reintentar), **smoke contra producción** (`app.scripts.smoke_prod`) y ping de UptimeRobot → `/health`.
- Últimos commits previos al rediseño: `acedc84`, `161026b`, `07bc042` (polling de mensajes en vivo cada 10 s).

### 3. Rediseño visual "LibreInmuebles 2.0" (septiembre 2026)

Iteración de UI completa sobre la Home y componentes clave. Se trabajó **sin commits** por decisión del usuario, iterando hasta que el resultado visual quedara a gusto. **Sin migraciones de código backend** en esta etapa (solo un catálogo, ver sesión E).

#### Sesión A — Tokens, tipografía y rearmado de la Home
- Paleta nueva **azul** en `index.css` (`brand-50…900`, `accent #16B8F5`, fondo `#F7F9FC`, `--shadow-card`/`--shadow-card-hover`, contenedor de 1240 px).
- Fuente **Inter** (400–800) en `index.html`, `theme-color #0b3157` y `favicon.svg` propio.
- Se instaló **`lucide-react` v1.48.0**. Ojo: esa versión **eliminó los iconos de marcas** (Instagram/Facebook/Twitter/X) → se resolvió con SVGs inline en el Footer.
- Componentes nuevos: `Hero`, `HeroSearch`, `BenefitsBar`, `CategoryGrid` (conteos reales por categoría), `CtaOwner`, `Footer`; rediseño de `PropertyCard` (badge de operación, ♡ local, precio con "/ mes|/ día", fila de iconos lucide) y `Navbar` **transparente sobre el hero** (blanca al hacer scroll / en otras rutas).
- Se borró el footer inline viejo del Home y se recompuso la Home: hero → beneficios → propiedades → categorías → CTA.
- El buscador del hero embebe `FilterBar` con prop `embedded` (renderiza `<div>` para no anidar `<form>`), y "Buscar" de la Navbar hace scroll suave a `#busqueda`.

#### Sesión B — Hero fotográfico real
- Fondo del hero: se reemplazó el placeholder (SVG) por la foto real **`FondoLibreInmueble.png`** (copiada de la raíz del repo a `frontend/public/images/`), referencia configurada en `config/images.js` (`HERO_IMAGE`).
- **Footer**: la ubicación quedó como **"Paso de los Libres, Corrientes, Argentina"** (era "Río Uruguay, Corrientes").
- Se eliminó `hero.svg` y se reinició el dev server de Vite.

#### Sesión C — Overlay del hero y fotos reales de categorías
- Overlay más **liviano** sobre el hero: `from-black/40 via-black/15 to-black/45` + sombras de texto para legibilidad.
- Fotografías reales para categorías (copiadas de la raíz a `frontend/public/images/`):
  - Casa → `casa.webp` · Deptos → `departamento.jpg` · Terrenos → `terreno.jpg` · Locales → `salon_comercial.jpg`
- `CATEGORY_IMAGES` actualizado; se borraron los SVG placeholder de categorías.

#### Sesión D — CTA con imagen de casa fusionada (la más iterada)
El objetivo: fondo de la tarjeta CTA con **gradiente azul + foto de casa real** visible a la derecha, sin línea de corte visible.

- Origen: `Fond.jpeg` (1599×1066) → convertido con Pillow (q85, method 6) a `cta-house-bg.webp` (1x, 323 KB) y `cta-house-bg-2x.webp` (2x, 743 KB).
- `CtaOwner.css` con `.cta-libre`: gradiente `90deg #0A1931 → #0E2F5F 48% → rgba(14,47,95,0.7) 60% → transparent 95%` + capa de `image-set` con `@supports`; `background-size: auto 140%`; `background-position: right center`; min-height 400/280 px (mobile/desktop); overlay 70 % en mobile; contenido en ~60 % desktop.
- **Lección clave (bug visual)**: un *fade*/degradé hacia el color del gradiente dejaba una **línea visible** entre la imagen y el fondo. La solución real fue que la imagen **ya traiga transparencia alfa verdadera**: se regeneró con RGBA (píxeles x<351 transparentes, rampa hasta x=1119, opacos después). Resultado: transición limpia.
- Se quitaron el degradé de Tailwind y el "watermark" Accede/Home del componente (el texto del CTA se mantuvo).

#### Sesión E — Catálogo real de barrios y selector en cascada
- El usuario aportó la **lista real de barrios** de Paso de los Libres. Se actualizó **en espejo**: `NEIGHBORHOODS` (frontend, `src/constants.js`, 38 ítems) y `SUGGESTED_NEIGHBORHOODS` (backend, `models/enums.py`, 39). El backend **no** valida contra la lista (solo longitud ≤100), por eso no hizo falta migración.
- **Decisiones del usuario**: incluir "255 Viviendas" y "132 Viviendas (Tablitas)"; la zona **Barrio 508** usa una **cascada**: al elegirla aparece un segundo select con "Barrio 508" / "Sector 300". No migrar datos (la BD de dev solo tenía "Centro").
- Se creó **`NeighborhoodPicker.jsx`**: dos `<select>` enlazados (lista completa + subopciones si el valor es padre de `NEIGHBORHOOD_SUBOPTIONS`), envuelto en un contenedor flex para compartir el ancho de la celda. API: `value`, `onChange`, `allowEmpty`, `emptyLabel`, `className`, `aria-label`s.
- Integrado en: `HeroSearch`, `FilterBar`, `Publish` y `EditProperty` (en los formularios, `onChange={(value) => set("neighborhood")({ target: { value } })}` porque el helper `set` espera un evento).
- **Tests**: `NeighborhoodPicker.test.jsx` con un `Harness` con `useState` (el componente es controlado). 38 tests frontend.

### 4. SEO básico (25/09/2026)

Objetivo: que Google encuentre e indexe el sitio (sin prerender ni dominio propio).

- **`frontend/public/robots.txt`**: permite el rastreo y apunta al sitemap.
- **`frontend/public/sitemap.xml`**: `/` (daily, 1.0) y `/legal` (monthly, 0.3).
- **`frontend/index.html`**: `canonical`, `og:url/site_name/locale/image` (usa `FondoLibreInmueble.png`), `twitter:card=summary_large_image` y bloque **JSON-LD `WebSite`**.
- **Por qué no aparecía en Google** (diagnóstico): SPA sin SSR + cold start de la API (Googlebot ve poca texto), sin sitemap/robots, dominio `.vercel.app` flamante sin Google Search Console ni backlinks, y factor tiempo.
- **Pendiente manual**: verificar el sitio en Google Search Console (prefijo de URL `https://libres-inmuebles.vercel.app`), enviar el sitemap y pedir indexación. Preciso acceso privilegiado para agregar el archivo/meta de verificación que genere GSC.
- **Verificación GSC (25/09/2026)**: meta `google-site-verification` insertado en `index.html` (commit `ba7ea60`) → **propiedad verificada** vía "Etiqueta HTML". Se intentó primero el método "Archivo HTML" pero falló porque el archivo `googleXXXXX.html` nunca se subió al repo — el meta tag es el método que funciona y queda permanente.

### 5. Exploración de monetización (sin desarrollar)

El usuario preguntó cómo generar ingresos **sin que el dueño pague más que a una inmobiliaria**. Se listaron modelos (destacados pagos, packs por tiempo, visa de contactos, suscripción Pro, servicios auxiliares flat, patrocinios locales, convenio municipal). **Decisión: por ahora solo ideas, no se implementa nada.** La base recomendada es "publicar gratis + destacar con tarifa plana".

### 6. SEO de contenido para keywords locales (25/09/2026)

Desplegados los 3 commits del rediseño+catálogo+SEO y verificada la propiedad en GSC (método Etiqueta HTML). Al pedir la indexación en GSC el usuario chocó con la **cuota diaria** ("Cuota superada") → Google indexa igual, solo más lento; se reintenta al día siguiente.

Para apuntar a búsquedas como "departamentos/alquileres en Paso de los Libres":
- `index.html`: title/description/OG reescritos con las keywords (p. ej. "Casas y departamentos en Paso de los Libres — Alquiler y venta, dueño directo").
- `Home.jsx`: bloque de texto SEO real bajo el CTA (qué encontrar, barrios mencionados, dueño directo sin comisiones).
- `PropertyDetail.jsx`: **JSON-LD `RealEstateListing`** por propiedad (precio, moneda, dirección, localidad/región, superficie, dormitorios/baños, imágenes, fecha), inyectado dinámico con limpieza al desmontar.

### 7. Términos y Condiciones, Privacidad y arreglo de fotos al publicar (14/10/2026)

**Páginas legales.** Se crearon `/terminos` y `/privacidad` (React, contenido en español, jurisdicción en Paso de los Libres, Corrientes; la Política se apoya en la Ley 25.326). Los TyC aclaran explícitamente que LibreInmuebles **no es inmobiliaria, corredor ni intermediario**, que solo el Propietario es responsable del contenido, y las reglas de moderación y de indemnidad.

- Datos del titular cargados: **Alesio Andrés Vieira Nogueira**, 5ta Sección Ombucito, Chacra 155, Paso de los Libres, Corrientes, CUIL 20-43.275.996-3.
- Correo de soporte: **soportelibreinmuebles@gmail.com** (decisión: Gmail dedicado por ahora; sin dominio propio aún).
- Render de markdown propio y sin dependencias: `frontend/src/lib/markdown.js` (títulos, listas, negritas y enlaces).
- Enlaces agregados en `Navbar.jsx` (desktop y móvil) y `Footer.jsx`; el footer ahora usa el correo real (antes `contacto@libreinmuebles.com`, un dominio inexistente).
- `Register.jsx`: checkbox **obligatorio** "Leí y acepto los Términos y la Política de Privacidad" (estado `acceptedTerms` separado del de la declaración de titularidad).
- Se creó `docs/manual-usuario.md` (manual para usuarios) y se corrigió en todos lados la URL del sitio a `https://libres-inmuebles.vercel.app` (antes apuntaba a un dominio inexistente).

**Falla reportada: "no se pueden agregar fotos al publicar".** Diagnóstico: el asistente de publicar **sí** permitía fotos, pero solo en el **último** paso; además, si fallaba la subida de una foto al publicar, el código **borraba la publicación recién creada** y se perdían todos los datos. Eso explicaba la experiencia (publicar sin foto y agregarla después editando). Se verificó el flujo original con un test temporal (pasaba) y se confirmó que el bundle desplegado en Vercel coincidía con el local.

Arreglo aplicado:

1. Nuevo orden de pasos: Operación y tipo → Datos del inmueble → **Fotos** → Servicios y contacto → Revisión (las fotos ya no quedan al final).
2. Previsualización de fotos con botón para **quitar** cada una y contador; se avisa si un archivo se omite (tipo/tamaño) o si se supera el máximo de 6.
3. **Nunca se borra la publicación si falla una foto**: la publicación se crea igual y, ante fallos de subida, se redirige a editar con aviso (sin perder los datos cargados). Solo se muestra error si falla la creación.
4. `uploadImage` con timeout propio de **120 s** (antes usaba el general de 40 s), para fotos grandes en conexiones lentas.
5. `Alert` con variante nueva `warning`; se agregaron `htmlFor`/`id` en los campos del formulario.
6. `EditProperty.jsx`: muestra el aviso recibido y, al agregar fotos, continúa con las demás si una falla (antes cortaba en el primer error).

Tests: +4 en `frontend/src/pages/Publish.test.jsx` (flujo con foto, quitar foto, no borrar ante fallo de subida, rechazo de tipo no permitido) → **42 tests frontend**.

**Nota de proceso (encoding):** una edición inicial con PowerShell (`Get-Content`/`Set-Content`) corrompió los acentos de un archivo legal; se detectó y se reescribieron los archivos en UTF-8. Evitar editar código con acentos usando ese método.

---

## Decisiones registradas

| Fecha | Decisión | Consecuencia |
| --- | --- | --- |
| Sep 2026 | **No commitear el rediseño hasta aprobación visual** | `git status` muestra el rediseño+SEO+catálogo como pendiente; se desharía si no quedara a gusto |
| Sep 2026 | Sin dominio propio por ahora | SEO básico sí; rankear "libres inmuebles" llevará meses y backlinks |
| Sep 2026 | Barrios: lista real + cascada "Barrio 508 → Barrio 508/Sector 300" | Catálogo se mantiene en espejo frontend/backend |
| Sep 2026 | No migrar datos de barrios | La BD no valida el catálogo; sin consulta de cambio |
| Sep 2026 | CTA: transparencia alfa real (no fade a color) | Imagen regenerada con RGBA de grado creciente |
| Sep 2026 | Monetización: solo brainstorm | El modelo elegido se implementó después: ver entrada de Oct 2026 |
| Oct 2026 | **Monetización implementada (backend)** | Gate de publicación por pago + destacados mensuales, cobro por transferencia con verificación manual del staff. Flag `payments_required` permite desactivar el gate (staging/tests). Sin pasarela de pago |
| Oct 2026 | Frontend de monetización pendiente | Falta `api/payments.js`, cola de pagos en staff, "Mis pagos" y el flujo de pago al publicar |
| Sep 2026 | SEO: robots + sitemap + JSON-LD, sin prerender | Espera verificación manual en GSC |
| Oct 2026 | Legal en español con jurisdicción local; TyC aclaran que la plataforma no es inmobiliaria | Sin dominio propio: correo dedicado `soportelibreinmuebles@gmail.com`; conviene revisión de un abogado antes de escalar |
| Oct 2026 | Ante fallo de subida de foto al publicar, **no** borrar la publicación | Se conserva el trabajo del usuario; se lo redirige a editar para reintentar |
| Nov 2026 | **Publicar es gratis**; solo el destacado sigue siendo pago | `payments_required` queda como flag legacy; `publication_paid` solo histórico. El dinero ya recibido por publicaciones no se toca sin decisión del usuario |
| Nov 2026 | Declaración de título/autorización **sí/no, sin archivos** | Evita pedir documentos sensibles; el incumplimiento se atiende por reportes/moderación |
| Nov 2026 | Bloquear 11 números de inmobiliarias locales y exigir teléfono al registrarse | Filtro automático sumado a la declaración jurada; no es verificación documental |
| Nov 2026 | Límite de 3 publicaciones vigentes + anti-duplicados (título, WhatsApp, hash de foto) | Desincentiva reventa de avisos y cuentas múltiples; staff/cuenta institucional exentos |

---

### 4. Monetización completa + revisión de publicaciones + panel de admin (oct 2026)

Se completó el flujo de monetización y se añadió un circuito de moderación de contenido
independiente del pago y del estado de disponibilidad.

- **Bug de publicación corregido**: `/publicar` estaba envuelto en `RequireOwner` y un
  buscador autenticado (rol por defecto, o cuenta staff promovida con `make_staff`) era
  redirigido silenciosamente a `/`. Ahora se muestra una compuerta "Activá tu perfil de Dueño
  Directo" (declaración de titularidad) en vez de redirigir; el staff también puede publicar.
  Nuevo endpoint `POST /auth/become-owner`.
- **Moderación de contenido**: `PublicationReviewStatus` (`pendiente`/`aprobada`/`rechazada`) +
  `review_note` en `Property`, migración `d4b8a1c2e6f9`. Las publicaciones nuevas quedan
  pendientes (flag `PUBLICATION_REVIEW_REQUIRED`, por defecto `true`; `false` publica directo,
  como en tests). El feed público y el detalle solo muestran las aprobadas; el dueño y el staff
  siempre las ven. Rechazar devuelve el crédito de publicación (pago desvinculado,
  `publication_paid=False`); editar una rechazada la vuelve a la cola (reconsumiendo el
  crédito si está disponible, para evitar publicar dos por un pago).
- **Destacado independiente**: `set_featured` no toca la revisión. Badge "Destacado" en
  `PropertyCard`/`PropertyDetail` y en el panel.
- **Panel unificado `/admin`** (tabs Publicaciones / Pagos / Reportes) con contadores en
  `/admin/overview`. `/moderacion` y `/pagos-cola` redirigen a `/admin`. Endpoints:
  `/admin/properties`, `/admin/properties/{id}/review`, `/admin/properties/{id}/featured`.
- **Datos bancarios**: Naranja X, titular Alan Gabriel Sanchez, CBU 4530000800012387560141,
  alias libre.inmueble; WhatsApp directo 5493772468309 para enviar el comprobante
  (`MyPayments` muestra los campos solo si están configurados y botón de WhatsApp).
- **Limpieza de datos**: `app.scripts.wipe_data` (`--yes`, `--keep-staff`) borra
  pagos/consultas/respuestas/reportes/imágenes/publicaciones/usuarios y los archivos de imagen
  (local + Supabase). Se documentó el comando para producción con credenciales de Supabase.
- Tests nuevos: `tests/test_admin.py` (16 casos) cubriendo revisión, devolución de crédito,
  destacado independiente, feed oculto, perfil de dueño, panel y 403/401.

Pendientes identificados (ideas para lo que falta):
- Notificaciones por email al dueño cuando su publicación se aprueba/rechaza (SMTP ya
  configurado; falta cablear eventos en `review`).
- Pasarela de pago real (Mercado Pago) para automatizar la verificación en vez de
  transferencia manual; hoy el staff verifica a mano.
- Vencimiento/renovación de publicaciones y destacados (recordatorios antes de caducar).
- Módulo de reportes con acción de suspensión de cuenta y auditoría.
- Panel de métricas (vistas por publicación, conversiones, pagos por mes).
- CUIL del titular pendiente de cargar en producción.
- Revisión legal de los textos (TyC/privacidad) antes de escalar.

## Pendientes

- [ ] Verificar dominio en **Google Search Console** y pedir indexación (necesita el código que genera GSC).
- [ ] Revisión de los textos legales por un abogado antes de escalar (el borrador ya refleja la política vigente).
- [ ] Notificar por email la aprobación/rechazo de publicaciones (el envío de consultas y el reset de contraseña ya funcionan; este evento sigue sin cablear).
- [ ] Evaluar dominio propio (`libreinmuebles.com.ar`) y migrar el correo a `soporte@…`.
- [ ] Rotar la clave SMTP si se compartió al pegarla en una plantilla `.env` (recomendado por seguridad; ya no está en el repo).
## 2026-10-29 — Fix: borrado de usuarios desde panel admin fallaba en producción
- **Síntoma**: el botón "Borrar" del panel no eliminaba usuarios; quedaban como `deleted_*@example.com`baneados.
- **Causa**: en el fallback de borrado crudo de `admin_panel.py` se usaba `DELETE FROM payments WHERE user_id = ...`, pero la columna real es `payer_id` → `UndefinedColumn` → caía siempre al fallback de desactivación.
- **Fix**: `user_id` → `payer_id` en `backend/app/api/routes/admin_panel.py`. Tests admin pasan (21).
- **2do fix (mismo día)**: el log de producción mostró el siguiente error en cadena: `inquiries.owner_id` y `reports.reported_user_id` tampoco existen (en `inquiries` el dueño se determina por `property_id`, y en `reports` solo hay `reporter_id`). Simplificadas ambas sentencias a `sender_id` / `reporter_id`; inquiries/replies/reports de las propiedades del usuario ya se borran por CASCADE al eliminar `properties`. Tests: 25 passed.

## 2026-10-30 — Footer: Instagram y WhatsApp de contacto
- Instagram real (`https://www.instagram.com/libreinmuebles`) en el icono del footer (antes era `#`).
- WhatsApp de contacto de LibreInmuebles (+54 9 377 468-309 → `wa.me/5493772468309`) agregado junto al email, con icono propio. Facebook/X siguen como placeholder sin URL.
- Verificado: `npm test` (43 passed) y `npm run build` OK.

## 2026-11-07 — Estados vendida / alquilada con banda diagonal

Pedido: que la publicación **no desaparezca** cuando se concreta la operación, y que muestre una banda cruzada (sup. izquierda) con VENDIDA o ALQUILADA según la operación, para señalizar al público que sí se concretan ventas/alquileres.

- **Backend**: PropertyStatus suma SOLD='vendida' y RENTED='alquilada' (enums.py). Migración f6c2a8d4e1b7 que hace ALTER TYPE property_status ADD VALUE IF NOT EXISTS en Postgres (con commit tras cada valor) y no-op en SQLite. communication_service.create_inquiry ahora bloquea consultas sobre finalizada/vendida/alquilada con mensaje genérico. El feed sigue excluyendo solo finalizada: vendida/alquilada quedan visibles con banda. El dueño elige el estado vía el selector de Mis publicaciones (o staff desde moderación).
- **Frontend**: STATUS_LABELS con los 5 estados; MyProperties suma las 2 opciones al selector + badges rojo/azul; PropertyCard y PropertyDetail muestran banda diagonal -45° (roja VENDIDA / azul ALQUILADA) sobre la foto, que reemplaza al badge pequeño; test de catálogo actualizado.
- **Verificación**: 54 tests backend de los archivos afectados verdes, 43 frontend verdes, npm run build OK, alembic upgrade head aplicado en dev local (SQLite). Pendiente: push a main → Render ejecuta la migración contra Supabase (ALTER TYPE no destructivo).

## 2026-11-12 — Panel admin: cambio de estado de propiedades

- **Contexto**: para marcar el dúplex de una dueña como alquilado se descartó resetear su contraseña (privacidad). Solución correcta: capacidad administrativa explícita.
- **Backend**: nuevo endpoint `PATCH /api/admin/properties/{id}/status` (staff), reutiliza `PropertyService.change_status`, que ya permitía staff. Sin migraciones.
- **Panel**: selector "Estado" por fila en Publicaciones + badge del estado actual (`PROPERTY_STATUS_LABELS` en `constants.js`).
- **Tests**: 2 nuevos en `tests/test_admin.py` (staff OK, no-staff 401/403). Suite admin 18/18.
- **Pendiente**: carrusel "Recientemente alquiladas" en la home cuando haya 3+ alquiladas (hoy: 1).

## 2026-11-13 — Carrusel "Recientemente alquiladas" en la home

- **Objetivo**: prueba social — mostrar publicaciones concretadas (status `alquilada`) en un carrusel horizontal con scroll snap + flechas, ubicado entre el listado de resultados y la grilla de categorías.
- **Implementación**: solo frontend (`RentedCarousel.jsx`), alimentado por la búsqueda pública existente `GET /properties?status=alquilada&limit=8&sort=newest`. Sin cambios de backend. Se oculta si hay <2 alquiladas y falla silenciosamente si la API no responde.
- **Tests**: 3 nuevos en `RentedCarousel.test.jsx` (oculto con <2, visible con 2+, falla silenciosa). Suite frontend 46/46, build OK.
- **Nota**: hoy solo hay 1 alquilada en prod (casa Ombucito); el carrusel aparece automáticamente al llegar a 2.
## 2026-11-13 · Alquiladas/vendidas fuera del listado público (solo carrusel)
- **Pedido del usuario**: las publicaciones alquiladas/vendidas deben aparecer únicamente en el carrusel "Recientemente alquiladas", no mezcladas con las vigentes en el listado de la home.
- **Backend**: `PropertyRepository._list` sin filtro de status explícito ahora excluye `finalizada`, `vendida` y `alquilada` (`NOT IN`). Con `status` explícito (como el que pide el carrusel) siguen consultables. Sin migraciones.
- **Tests**: nuevo `test_feed_excludes_alquilada_y_vendida_del_listado_publico` en `test_properties.py` (vigente visible; alquilada/vendida fuera del feed pero alcanzables por filtro). 22/22 properties + 27/27 comms/moderación verdes.
- **Nota frontend**: el carrusel ya pedía `status=alquilada` explícito, por lo que no requirió cambios.


## 2026-11-13 — Nombre del dueño por publicación + cuenta institucional

- Nuevo campo `properties.owner_name` (opcional, String(120)): nombre del dueño real que el publisher escribe al publicar/editar. Migración `a1b2c3d4e5f7_property_owner_name`.
- Backend: `PropertyCreate`/`PropertyUpdate` aceptan `owner_name` (nullable); la ficha detallada lo devuelve. Publicaciones viejas quedan con `NULL` y siguen mostrando el nombre del perfil.
- Frontend: input "Nombre del dueño (opcional)" en Publicar y Editar (junto al WhatsApp); la ficha pública muestra `owner_name` si existe, y en ese caso **oculta el email del publisher** y su botón mailto (el contacto se hace por WhatsApp o por el formulario de consulta de la plataforma).
- Cuenta institucional: script `app.scripts.rename_publisher_account` renombra el perfil de `alesioandresv@gmail.com` a "Libre Inmuebles" sin tocar email/rol de admin. Pendiente de correr en producción tras el deploy:
  `python -m app.scripts.rename_publisher_account "Libre Inmuebles"`
- Verificado: 121 tests backend (por módulos, la suite completa excede el timeout del terminal), 46 tests frontend, `vite build` OK.

## 2026-11-13 — Deploy caído por driver asyncpg + alcance de la cuenta institucional

- **Causa del deploy fallido**: el log de Render mostraba `sqlalchemy.dialects.postgresql.asyncpg ... SSL/TLS required`. La `DATABASE_URL` de producción estaba usando el driver `asyncpg` (no es el que instala `requirements.txt`, que trae `psycopg`). `config.py` ahora normaliza cualquier esquema Postgres (`postgres://`, `postgresql://`, `postgresql+asyncpg://`, `postgresql+psycopg2://`) a `postgresql+psycopg://`, traduce `ssl=require` a `sslmode=require` y agrega TLS automáticamente para hosts de Supabase. Así el arranque (`alembic upgrade head`) ya no depende de cómo se copió la cadena desde el panel de Supabase.
- **Renombre automático del perfil**: migración `b3c4d5e6f7a8_rename_institutional_account` hace `UPDATE users SET first_name='Libre', last_name='Inmuebles' WHERE lower(email)=<institutional_email>`. Corre sola en el deploy; no toca el email de login ni el rol de admin. El script `rename_publisher_account` queda como alternativa manual.
- **Alcance solo para `alesioandresv@gmail.com`**: nuevo setting `INSTITUTIONAL_EMAIL` (default `alesioandresv@gmail.com`). El campo "Nombre del dueño" del formulario de Publicar/Editar solo se muestra a esa cuenta (`can_publish_for_others` en `/auth/me`); el backend ignora `owner_name` si lo manda cualquier otra cuenta.
- **Privacidad**: en las publicaciones de la cuenta institucional el backend devuelve `contact.email` y `contact.phone` en `null` (nunca se muestran el Gmail ni el teléfono del perfil). El contacto queda por el WhatsApp cargado en cada publicación y por el formulario de consulta. La ficha pública muestra `owner_name` si existe y, si no, el nombre del perfil (que para esa cuenta es "Libre Inmuebles").
- **Bug corregido**: en `PropertyDetail.jsx` se usaba `displayedOwnerName` antes de declararlo (TDZ), lo que rompía la ficha de cualquier propiedad. Ahora se declara antes del mensaje de WhatsApp.
- **Admin**: las tablas de publicaciones y reportes muestran el nombre real del dueño (`owner_name`) cuando está cargado, manteniendo el email de la cuenta para identificar quién publicó.
- **Verificado**: 127 tests backend completos, 48 tests frontend, `vite build` OK, `alembic upgrade head` local hasta `b3c4d5e6f7a8`.
- **Corrección (ver entrada siguiente)**: los logs con `asyncpg`/`SSL/TLS required` y `[entrypoint] aplicando migraciones` **no eran de este servicio**, sino del servicio `Tempus` (Docker). La causa real del 500 fue otra migración.

## 2026-11-13 — Causa raíz del 500 en producción: migración que se auto-revertía

- **Corrección del diagnóstico anterior**: los logs con `asyncpg` / `SSL/TLS required` y `[entrypoint] aplicando migraciones (rol de DDL)` pertenecen al servicio **`Tempus`** (`srv-db7ajkfavr4c73ffst10`, runtime Docker, `backend/migrations/env.py` + `backend/docker-entrypoint.sh`). El servicio **`libreinmuebles-api`** (`srv-daq2us142hec73aklft0`) sí despliega `alesioandresv-ops/LibresInmuebles@main` en runtime Python y el deploy de `64f1d8b` quedó **live**. Ningún cambio de repo hacía falta.
- **Síntoma real**: `GET /properties*` devolvía **500** en producción. Logs del servicio: `psycopg.errors.UndefinedColumn: column properties.owner_name does not exist`; en la base, `alembic_version = d4b8a1c2e6f9`.
- **Causa raíz**: la migración `f6c2a8d4e1b7_sold_rented_status` llamaba `bind.commit()` dentro de `upgrade()`. Ese commit confirmaba el `ALTER TYPE property_status ADD VALUE` pero **rompía el contexto transaccional de Alembic**: la fila de `alembic_version` nunca avanzaba y todo lo que venía después (`ADD COLUMN properties.owner_name`, renombre del perfil institucional) se descartaba al cerrarse la conexión. Por eso, desde el 2026-11-07, **cada arranque reintentaba la misma migración** (`Running upgrade d4b8a1c2e6f9 -> f6c2a8d4e1b7`, 13 veces en los logs) y ninguna migración posterior llegó nunca a la base.
- **Fix**: se quitó el `bind.commit()`; la migración ahora consulta `pg_enum` y solo ejecuta `ALTER TYPE ... ADD VALUE IF NOT EXISTS` para los valores que falten (idempotente, sin salir de la transacción). Con eso `alembic upgrade head` aplicó `f6c2a8d4e1b7 → a1b2c3d4e5f7 → b3c4d5e6f7a8` en una sola transacción.
- **Aplicado en producción**: `alembic upgrade head` contra Supabase → `alembic_version = b3c4d5e6f7a8`, `properties.owner_name` creada, perfil `alesioandresv@gmail.com` renombrado a "Libre / Inmuebles" (email y rol de admin intactos). `GET /properties` volvió a **200** (antes 500) sin necesidad de redeploy.
- **Lección**: nunca llamar `commit()`/`rollback()` sobre la conexión dentro de una migración de Alembic. Si un DDL exige autocommit (p. ej. `ALTER TYPE ... ADD VALUE` en Postgres < 12), usar `context.autocommit_block()` en lugar de tocar la conexión.

## 2026-11-22 — Publicación gratuita para dueños directos + control anti-inmobiliaria

**Diagnóstico del pago corregido.** La sospecha inicial era que los dueños habían pagado y el sistema no los mostraba. En realidad, `publication_paid: false` en producción no indica falta de pago: el propio usuario activaba ese campo manualmente cuando recibía la transferencia. El dinero **sí** se cobró y no se perdió. Igualmente se decidió cambiar el modelo: **publicar es gratis** y solo el **destacado** sigue siendo de pago. No se modifica ni se reembolsa nada histórico sin decisión explícita del usuario.

**Respuesta a la pregunta original**: antes de este cambio, ¿se evitaba que inmobiliarias publicaran? **Solo parcialmente**: por declaración jurada, por el rol de dueño y por reportes/moderación. No existía ninguna verificación real de titularidad ni bloqueo de teléfonos. Ahora se suman controles automáticos, pero la declaración sigue siendo una declaración (sin documentos).

### Backend

- `Settings.payments_required = False` queda como flag **legacy**: ya no habilita ni bloquea la creación de publicaciones. `publication_paid` pasa a ser dato histórico (los pagos de publicación ya registrados se conservan y el staff puede seguir viéndolos como "Pago histórico"). Se mantuvo el endpoint de pagos por compatibilidad, pero la UI ya no ofrece ese concepto.
- **Teléfono obligatorio** al registrarse y **bloqueo de 11 números de inmobiliarias locales**, normalizados con el nuevo `app/core/phones.py`. Acepta formatos `+549…`, con espacios y guiones. Se aplica al registrarse (teléfono y WhatsApp) y al cargar el WhatsApp de una publicación. Nuevos números se pueden sumar con `BLOCKED_PHONE_EXTRA_NUMBERS` sin reemplazar la lista base.
- **Declaración de título/autorización sí/no** (`User.has_title_or_authorization`), sin subir archivos: se exige en `UserRegister` y en `POST /auth/become-owner`. Si es "no", no se puede publicar. Las cuentas existentes que ya habían declarado titularidad se habilitan en la migración para no dejarlas fuera.
- **`PropertyService.create()` sin gate de pago** y con commit único al final: se eliminó el bug por el cual `PropertyRepository.create()` hacía `commit()` antes del 402 y dejaba publicaciones huérfanas. Ahora validation fallida = cero filas creadas.
- **Límite de 3 publicaciones vigentes** por cuenta (`MAX_ACTIVE_PROPERTIES`); no cuentan rechazadas, finalizadas, vendidas ni alquiladas. Staff y cuenta institucional quedan exentos para cargar inmuebles de terceros.
- **Anti-duplicados**: título repetido del mismo dueño (normalizando espacios/mayúsculas), WhatsApp repetido en otra publicación vigente de otro dueño y foto repetida por `sha256` (`PropertyImage.sha256` + índice). Todo devuelve 409 con mensión claro en español.
- **Migraciones**: `c4d5e6f7a8b9_owner_title_flag` y `d5e6f7a8b9c0_image_duplicate_hash`. Se detectó y corrigió un error antes del deploy: `c4d5...` apuntaba a `f6c2a8d4e1b7`, lo que dejaba **dos cabezas** (la cadena real es `f6c2 → a1b2 → b3c4`). Se cambió `down_revision` a `b3c4d5e6f7a8`; `alembic heads` devuelve una sola cabeza y `alembic upgrade head` se aplicó correctamente en local (`b3c4 → c4d5 → d5e6`).

### Frontend

- `Register.jsx`: teléfono obligatorio; la declaración jurada y la pregunta sí/no de título/autorización solo aparecen para quien elige publicar. `Protected.jsx`: la activación de dueño también exige responder "Sí".
- `Publish.jsx` y `EditProperty.jsx`: ejemplos de título y descripción como `placeholder` + texto de ayuda, para no tener que borrar y reescribir. Se quitó el banner de "pago único por propiedad" y el enlace a pagos cuando llegaba un 402 (ya no existe).
- `MyPayments.jsx`: solo permite declarar **destacados**; la navegación dice "Destacados". Panel admin: badge "Publicación gratuita" (o "Pago histórico" para los registros viejos) y textos sin referencias al crédito de publicación.
- Proxy de Vite ampliado con `/payments` y `/admin` (también en el panel admin legacy).

### Verificación

- **137 tests backend** en verde, incluido el nuevo `tests/test_owner_policy.py` (10 casos: normalización de teléfonos, teléfono obligatorio, números bloqueados, título/autorización "no", límite de 3, duplicados por título/contacto/foto).
- **53 tests frontend** en verde (nuevos `Register.test.jsx` y casos en `Protected.test.jsx` / `Publish.test.jsx`). `npm run build` OK (SPA y panel admin legacy, que se recompiló en `backend/app/admin_dist` con los mismos textos).
- **Smoke contra producción** (`app.scripts.smoke_prod`): `/health`, `/properties` (4 publicaciones) y detalle → 200. Sigue sirviendo el código anterior hasta el `push` a `main`.
- Actualizados `.env.example`, `.env.example.prod`, `render.yaml`, `README.md`, `docs/ER.md`, `docs/manual-usuario.md` y `sitemap.xml`.

### Requiere intervención del usuario (no se pudo hacer desde el repo)

1. **Correo/SMTP**: las credenciales de producción siguen vacías; sin ellas no hay emails transaccionales (el reset de contraseña solo se loguea). Hace falta SMTP_HOST/USUARIO/PASSWORD (Brevo, SendGrid, Gmail con app password) en Render.
2. **Variables de Render/Vercel**: conviene borrar o poner en `false` la variable `PAYMENTS_REQUIRED` si quedó en `true`, y cargar `MAX_ACTIVE_PROPERTIES=3`. La lógica ya no depende de esos valores, pero evita confusión operativa.
3. **Pagos históricos de publicación**: decidir qué hacer con quienes pagaron antes del cambio (crédito para destacado, reembolso o simplemente dejar el registro como histórico). No se tocó ningún dato de pagos.
4. **Revisión legal** de términos/privacidad para reflejar la nueva política de "sin documentos, declaración + moderación".
5. **Deploy**: hacer `push` a `main` para que Render aplique las dos migraciones y Vercel publique el frontend. No se hizo commit ni push en esta sesión.

## 2026-11-23 — Cierre: SMTP en Render, pagos históricos y documentación

- **SMTP resuelto por el usuario**: credenciales cargadas en Render → Environment y `FRONTEND_URL` confirmado. Se quitaron las variables SMTP de `render.yaml` (Render preserva las existentes aunque no figuren en el Blueprint) y se limpió la clave que había quedado en las plantillas `.env.example` / `.env.example.prod`. **Recomendación pendiente**: rotar esa clave si se compartió y verificar el reset de contraseña en producción (en logs debe aparecer el envío real, no `[EMAIL DEV]`).
- **Pagos históricos: decisión cerrada.** El usuario confirmó que **ya se reembolsó** y que los `Payment(kind=publicacion)` se conservan **solo como registro histórico**, sin créditos ni reclamos. No se modifica la base. En consecuencia se quitó el código que devolvía créditos al rechazar una publicación (`PropertyService.review`) y el que marcaba `publication_paid` al aprobar un pago legacy (`PaymentService.review`).
- **Textos legales**: `/terminos` y `/privacidad` actualizados (teléfono obligatorio, declaración sin documentos, publicación gratis, destacado opcional, límite de 3, duplicados, hash SHA-256 de fotos y Brevo como encargado del correo). Sigue recomendable la revisión de un abogado antes de escalar.
- **Auditoría documental**: `plan.md` (sección 8), `AGENTS.md`, `README.md`, `docs/ER.md` (se suman `Payment` e `InquiryReply` y se actualiza la carga de relaciones) y las plantillas `.env` quedaron alineadas con el código. Se conservan las entradas históricas de esta bitácora; solo se limpió la lista "Pendientes".
- **Verificación**: **137 tests backend**, **53 tests frontend**, `npm run build` OK, build del panel admin OK y `alembic heads` con una sola cabeza. Tras el `push`, Render aplica `c4d5e6f7a8b9` y `d5e6f7a8b9c0` y Vercel publica la SPA; reforzar el smoke de producción una vez finalizado el deploy.

## 2026-11-23 — Fix: migración `c4d5e6f7a8b9` fallaba en Postgres

- **Síntoma**: el deploy en Render terminaba con status 1. El log mostraba `psycopg.errors.UndefinedFunction: operator does not exist: boolean = integer` en `UPDATE users SET has_title_or_authorization = 1 WHERE ... declaration_titular = 1`.
- **Causa**: la migración usaba `1` para columnas `Boolean`. SQLite lo tolera (por eso pasó en local), pero PostgreSQL exige `TRUE`/`FALSE`.
- **Fix**: se reemplazaron los literales por `TRUE` en ambos lados del `WHERE`; `alembic upgrade head` sobre una BD SQLite temporal recorrió las 10 revisiones sin errores.
- **Estado en producción**: la transacción de Alembic se revertió, por lo que la versión sigue en `b3c4d5e6f7a8` y el nuevo `push` reintenta la migración corregida. El health check seguía respondiendo 200 con la instancia anterior mientras tanto.

## 2026-11-23 — Correo transaccional: de SMTP a la API HTTPS de Brevo

- **Diagnóstico**: el reset de contraseña no llegaba. Los logs pasaron por tres estados, cada uno con una causa distinta: `[EMAIL DEV]` (variables no cargadas en Render), `socket.gaierror` (el host copiado de la plantilla era `smtp.brevo.com`, inexistente; el correcto es `smtp-relay.brevo.com`) y finalmente `TimeoutError` al conectar a `smtp-relay.brevo.com:587`.
- **Causa raíz**: Render bloquea el tráfico saliente SMTP en los planes gratis (puertos `25`, `465` y `587`, changelog del 16/09/2025). No hay combinación de host, puerto o clave que funcione en Render Free; hacía falta un plan pago o usar HTTPS.
- **Solución**: `email_service.py` ahora envía por `POST https://api.brevo.com/v3/smtp/email` cuando está definida `BREVO_API_KEY`. El fallback SMTP queda solo para desarrollo local y `[EMAIL DEV]` para cuando no hay ningún proveedor configurado. `SMTP_FROM` se parsea como `Nombre <email>` y debe ser un remitente verificado en Brevo.
- **Pendiente operativo**: generar una **API key** de Brevo (distinta de la clave SMTP `xsmtpsib-…`), cargarla como `BREVO_API_KEY` en Render → Environment y hacer *Save and deploy*. Después verificamos el reset en producción; en logs debe aparecer `Email enviado a … [Brevo API]`.
- **Documentación**: `AGENTS.md`, `README.md`, `.env.example` y `.env.example.prod` actualizados para no repetir el host equivocado ni sugerir SMTP en Render Free.

---

### Publicación inmediata dentro del límite; revisión manual solo al exceder (05/12/2026)

**Pedido del usuario**: que las publicaciones se publiquen al instante (con foto) sin esperar su aprobación; la revisión manual pasa a aplicarse **solo cuando el usuario excede el límite de publicaciones vigentes** (anti-spam / anti-inmobiliarias), y de esa cola él se encarga.

- **Backend** (`PropertyService`): `create()` ya no pone `PENDING` por defecto. Calcula `over_limit` (`_exceeds_publish_limit`: activas >= `max_active_properties`, con exención de staff/cuenta institucional). Si la revisión está activa (`PUBLICATION_REVIEW_REQUIRED=true`) y `over_limit`, la nueva publicación nace `PENDING` (en vez de 409); si no, nace `APPROVED` y es visible al instante. Sin revisión activa (dev/tests), el límite sigue bloqueando con 409.
- **Edición de rechazadas**: si el dueño corrige una rechazada y sigue sobre el límite, vuelve a la cola (`PENDING`); si ya no lo excede (por ejemplo, finalizaron/vendieron otra), se re-publica `APPROVED` al instante.
- **Frontend**: copy actualizado en `PropertyDetail`, `MyProperties` y `constants.js` ("Pendiente de revisión", explicando que aplica al superar el límite).
- **Tests**: `test_admin.py` reescrito en el circuito de revisión (publicación inmediata dentro del límite, cola al exceder, republicar gratis, edición dentro/fuera del límite, destacados, panel); `test_owner_policy.py` sin cambios de fondo. **141 tests backend en verde**.
- **Doc**: `docs/manual-usuario.md` y textos de UI alineados. Sin migraciones (no cambió el esquema).
- **Pendiente de deploy**: cambiar `PUBLICATION_REVIEW_REQUIRED` en Render **no es necesario** (la lógica ya no depende de ese flag para los primeros 3 avisos); quedará `true` y solo gatilla la cola para publicaciones sobre el límite.

## 2026-12-30 — Caída por pausa de Supabase, keep-alive diurno y blindaje integral (backend, SPA y admin)

### Incidente en producción y causa raíz

- **Síntoma**: la API en Render dejó de responder o fallaban las consultas y las fotos.
- **Causa raíz confirmada**: el proyecto de **Supabase Free** (`hxgryjxtoycrlzwuemme`, región `sa-east-1`) se **pausó automáticamente por inactividad de Postgres**. El monitor de UptimeRobot pingueaba `/health` cada 5 min, que **no ejecuta ninguna query contra la base**: eso mantenía el proceso de Render despierto (y consumiendo ~720 h/mes del pool de 750 h), pero para Supabase no había actividad en Postgres durante días → pausa del proyecto (afecta también a Storage).
- **Recuperación manual**: el usuario hizo clic en **Resume project** en Supabase; se verificó en producción `/health` 200, `smoke_prod` OK y foto de Storage devolviendo 200 (~03:18 UTC). Se habilitó GitHub Actions en `alesioandresv-ops/LibresInmuebles`.

### Cambios de arquitectura y resiliencia (Backend)

- **Healthchecks separados** (`routes/health.py`):
  - `/health` sigue siendo liveness puro (no toca BD, ideal para `healthCheckPath` de Render).
  - `/health/db` (y alias `/ready`) hace `SELECT id FROM properties LIMIT 1` real: prueba que Postgres responde **y** genera actividad en Supabase para evitar la auto-pausa. Devuelve 200 o **503 con `Retry-After`** (`15` en fallo de BD, `30` en migraciones con error) y `Cache-Control: no-store`, sin filtrar detalles del error SQL. Rate limit 120/min por IP.
- **Arranque desacoplado de migraciones**: antes `startCommand` corría `alembic upgrade head` **antes** de levantar `uvicorn`: si Postgres estaba dormido o pausado, el deploy fallaba y Render no dejaba arrancar la instancia. Ahora `render.yaml` y `Procfile` ejecutan **solo `uvicorn`**, que abre `$PORT` al instante. `lifespan` lanza `start_background_migrations()` (`core/migrations.py`): thread daemon, `pg_try_advisory_lock` (`730194825631`) para serializar entre instancias, backoff `(10,20,30,60,60,60)` ante `OperationalError`/`InterfaceError`/`MigrationLockTimeout`, y estado consultable vía `get_migration_status()` (reflejado en `/health/db`). Nuevo flag `DB_AUTO_MIGRATE` (default `true`, `false` en tests). `alembic/env.py` respeta loggers existentes (`disable_existing_loggers=False`) y escapa `%` (`%%`).
- **Pool y timeouts de Postgres** (`core/database.py`): `connect_timeout=10`, `statement_timeout=30s`, `lock_timeout=10s`, `idle_in_transaction_session_timeout=60s`, `pool_pre_ping=True`, `pool_size=5`, `max_overflow=5`, `pool_timeout=20`, `pool_recycle=300` (configurables por env). Evita que conexiones colgadas tras una reanudación de Supabase bloqueen los workers para siempre. En SQLite se fuerza `PRAGMA foreign_keys=ON`.
- **Rate limiting acotado** (`api/ratelimit.py`): `rate_allow(identity, limit, window_seconds=60)` con 64 locks *striped*, purga de entradas inactivas (>1 h) cada 200 llamadas y **tope duro de 10 000 identidades** (evita OOM si alguien rota IPs/identificadores). `RATE_LIMIT_ENABLED` ahora es `True` por defecto. Se desactiva en tests junto con reset de flags en `conftest.py` (`clear_rate_limits()`).
- **Seguridad en login y admin `/api/admin`**:
  - `verify_password_constant_time` ejecuta bcrypt incluso para email inexistente (hash dummy válido de 60 chars) → mitiga enumeración de cuentas por tiempo de respuesta, tanto en `/auth/login` como en `/api/admin/login`.
  - `/api/admin/login` devuelve siempre 401 `"Email o contraseña incorrectos."` (ya no distingue usuario inexistente, clave errónea ni cuenta no-staff) y aplica rate limit por IP (8/min) y por IP+email (4/min).
  - `list_users` es estrictamente **solo lectura**: ya no reescribe ni commitea emails corruptos en GET (usa placeholder solo en la serialización de salida si `EmailStr` falla).
  - Guardias en `update_user`/`delete_user`/`reset_password`: no autobaneo ni auto-quitarse staff, ni borrarse a sí mismo; la cuenta institucional no se puede desactivar ni borrar; un admin no puede desactivar, quitar staff, borrar ni resetear la clave de **otro** admin.
- **Integridad transaccional y pagos**:
  - Se quitó `delete-orphan` de `Property.payments`. Antes de borrar publicaciones se hace `UPDATE payments SET property_id = NULL` explícito (la FK tiene `ondelete="CASCADE"`) dentro de **una única transacción** (`PropertyService._delete_property_atomic`), junto con replies, consultas, reportes e imágenes. Si el commit falla → rollback completo y la publicación sigue intacta con sus pagos.
  - `admin delete_user` ahora hace **una sola transacción SQL** (sin `print` ni fallback que renombraba emails a `deleted+...`): borra replies del usuario **y** los hilos que inició en casas de terceros (con sus respuestas) y los hilos de sus propiedades, reportes, pagos propios, propiedades e imágenes, y conserva los **pagos de terceros** con `property_id=NULL` y `reviewed_by_id=NULL`. El email queda libre para volver a registrarse. Los archivos de storage se borran **después** del commit (best-effort, logueado).
  - `add_image` lee una sola vez acotada en memoria (`read_bounded`), aplica tope `MAX_IMAGES_PER_PROPERTY` (default **12**, error 400 en español) y si el commit falla borra el objeto recién subido a Supabase para no dejar huérfanos. Los borrados de imágenes limpian storage tras el commit sin romper la respuesta si falla la limpieza.
- **Errores de storage y excepciones**: `supabase_storage.py` envuelve fallos de red/timeout/HTTP en `StorageApiError`, que se traduce a **503 en español** con `Retry-After: 15`. Nuevo `ServiceUnavailableError`. `IntegrityError` devuelve 409 genérico en español sin exponer SQL. Catch-all 500 genérico.
- **Correos fuera del request**: `forgot_password`, `create_inquiry` y `create_reply` envían emails con `BackgroundTasks` de FastAPI (no bloquean la respuesta HTTP si Brevo tarda), escapan HTML con `html.escape` y capturan strings antes de cerrar la sesión de BD.
- **Privacidad institucional**: el email y teléfono de la cuenta institucional se ocultan también en `/inquiries/sent` (`recipient_email`/`recipient_phone`) y `/inquiries/inbox` (`sender_email`/`sender_phone`), además del detalle de publicación.
- **Rendimiento y consultas**: `PropertyService._ensure_no_duplicate_listing` pre-filtra por SQL (título del dueño normalizado en Python tras candidatos SQL; teléfonos de otros dueños por últimos 6/4/2 dígitos + comparación normalizada) en lugar de traer toda la tabla. `PaymentService.list_all` usa `joinedload` en `payer`, `property_ref`, `reviewer` (sin N+1).

### Cambios en Frontend SPA (`frontend/`) y Panel Admin (`admin-panel/`)

- **`api/client.js`**: timeout default **75 s** (cubre cold starts de Render), **reintento automático solo en GET** (1 vez, configurable `retries`/`retryDelayMs`) ante timeout, `TypeError` de red o status 502/503/504 — **nunca** reintenta POST/PUT/DELETE para no duplicar publicaciones/mensajes ni reintenta 401. Mensajes de red y 502/503/504 en español ("puede estar arrancando…"). Parseo JSON protegido con `try/catch` (respuestas HTML de proxy no rompen con `SyntaxError`).
- **Sesión resiliente (`AuthContext.jsx` + `Protected.jsx`)**: si `GET /auth/me` falla por timeout, red o 5xx, **ya no borra el token ni manda al login**; guarda `sessionError` y expone `retrySession`. Los guards (`PublicOnly`, `RequireAuth`, `RequireOwner`, `RequireStaff`) muestran tarjeta **"No pudimos verificar tu sesión"** con botones **Reintentar** y **Cerrar sesión**. Solo un 401 real cierra sesión.
- **Otros fixes frontend**:
  - `legal.js` `templateDownloadUrl` usa `assetUrl(...)` apuntando a la API (antes devolvía `/legal/templates/...` relativo y en Vercel el rewrite `/(.*) → /index.html` descargaba el HTML de la SPA en vez del archivo legal).
  - `Moderation.jsx`: pestaña "Todos" (`status === ""`) ya no filtraba todo a lista vacía; actualiza `total` al sacar items del filtro y usa `setBusyId(r.id)` también al finalizar la publicación (evitaba estados de botón cruzados).
  - `PropertyDetail.jsx`: imágenes del JSON-LD `RealEstateListing` se normalizan a URL absoluta con `window.location.origin`. Cuando `contact.email`/`contact.phone` vienen ocultos (cuenta institucional), el texto orienta a escribir por WhatsApp (que usa `contact.whatsapp` del aviso y sigue disponible) o por el formulario.
  - `Messages.jsx`: cuando `sender_email` o `recipient_email` vienen ocultos por privacidad institucional ya no se renderiza un enlace roto `mailto:null`; se ofrece continuar por el chat o WhatsApp del aviso (solo si está cargado).
  - `Home.jsx`: eliminado `ref` `initial` sin uso. `Publish.jsx` y `EditProperty.jsx` alineados al tope de **12 fotos** con aviso y bloqueo en UI.
- **Panel Admin (`admin-panel/`, servido en `/admin/` desde `backend/app/admin_dist`)**:
  - `client.js` con timeout 75 s, 1 reintento GET, errores de red/timeout en **español** (antes decía literalmente `"Timeout"` o `Failed to fetch` en inglés) y JSON seguro.
  - `AuthContext.jsx` hidrata `user` al recargar la página llamando a `GET /auth/me` cuando hay `admin_token` guardado (antes tras un F5 `user` quedaba en `null`, no se veía el email en el menú y un token no-staff pasaba el guard). `RequireStaff` verifica `loading`, `sessionError` con opción de reintentar y que `user.is_staff` sea `true`.
  - Recompilado con `npm run build` en `backend/app/admin_dist` (versionado en git).

### Keep-alive diurno (07:00–00:59 Argentina) y límites del plan gratuito

- Nuevo workflow `.github/workflows/keep-alive.yml`: cron `*/10 10-23,0-3 * * *` (UTC) = **07:00 a 00:59 hora Argentina** cada 10 min (~18 h/día ≈ **540 h/mes**) golpeando `https://libreinmuebles-api.onrender.com/health/db` con `curl` y reintentos, más disparo manual `workflow_dispatch`. Deja de madrugada (01:00–06:59 ART) sin pings para que Render duerma y ahorre horas dentro del pool de **750 h/mes** que se comparte con `Tempus`.
- **Importante sobre UptimeRobot**: si el monitor existente sigue pingueando `/health` cada 5 min **las 24 h**, Render nunca dormirá (≈720 h/mes) y podría consumir el pool compartido. Además `/health` solo no evita la pausa de Supabase (ya no importa porque `/health/db` sí toca la BD). Recomendación documentada al usuario: pausar UptimeRobot o restringirlo a horario diurno (o apuntarlo a `/health/db` en horario).
- **Limitaciones de GitHub Actions cron**: puede correr con algunos minutos de demora en horas pico y GitHub **desactiva los workflows `schedule` tras 60 días sin commits** en el repo (se reactivan con un push o *Run workflow*). Pushear archivos bajo `.github/workflows/` requiere scope OAuth `workflow` (se gestionó `gh auth refresh --scopes workflow`).

### Verificación

- **156 tests backend verdes** (`pytest tests -q`, 9 min 27 s en esta máquina; incluye los 14 casos nuevos de `tests/test_reliability.py` + verificación extra del inbox institucional). Se limpiaron además 2 nombres duplicados en `test_admin.py` y una aserción tautológica en `test_payments.py`.
- **60 tests frontend verdes** (`vitest run`, 8 archivos) y `npm run build` de producción OK (también `admin-panel` recompilado en `backend/app/admin_dist`).
- Alembic: una sola cabeza (`d5e6f7a8b9c0`), `alembic upgrade head` aplicado desde cero sobre SQLite temporal sin errores. YAML del workflow validado.

### 30. Sprint 1-6 crecimiento/conversión (, en curso de verificación)

**Objetivo**: mejorar conversión, confianza y visibilidad orgánica sin costo fijo (Render/Supabase/Vercel free), manteniendo la política "solo dueño directo" y la privacidad de contacto.

**Cambios implementados (código listo, verificación final en curso):**
- **Contacto/registro (regla de negocio):** en el detalle, el visitante anónimo ve el CTA "Escribir por WhatsApp" pero al click se redirige a /registro (o login) con rom + intent=whatsapp; tras iniciar sesión vuelve al aviso y recién ahí ve el contacto real. El backend (GET /properties/{id}) ya no expone número/email/teléfono a anónimos: devuelve solo whatsapp_available (sin datos sensibles). Usuarios autenticados mantienen el contacto permitido; la cuenta institucional sigue sin exponer datos personales.
- **Teléfono por rol:** obligatorio solo para propietario; opcional para uscador (validación frontend + backend uth schema/service). Mensaje y UI adaptados.
- **Anti-spam / protección Brevo (plan free):** rate limit por IP y por usuario en POST /inquiries y POST /inquiries/{id}/replies (reutiliza pi/ratelimit.py), con respuesta 429 en español y Retry-After: 60.
- **SEO/compartir ():** nuevo endpoint GET /sitemap.xml dinámico (solo publicaciones aprobadas disponibles/en negociación) y GET /share/properties/{id} (HTML con OG/Twitter/canonical + redirect a la SPA) para que WhatsApp/redes muestren preview real. rontend/public/robots.txt apunta al sitemap de la API. usePageTitle actualiza canonical/description/OG por ruta; el detalle agrega "Compartir por WhatsApp" (usa /share/...) y "Copiar link".
- **Plantillas legales:** redacción orientativa (sin afirmar como vigentes normas/plazos específicos; disclaimer visible en web y dentro del .doc descargado). Se agregaron 3 plantillas: recibo de seña/reserva, recibo de pago de alquiler y checklist anti-estafa. Legal.jsx actualizado.
- **Imágenes (ahorro de storage/ancho de banda):** StorageService normaliza orientación EXIF, limita lado máximo, guarda WebP optimizado y genera miniatura _thumb.webp; el borrado limpia también la miniatura. PropertyCard carga miniatura con lazy y fallback al original.

**Verificación:**
- Frontend: 
pm test OK (8 archivos, 60 tests) y 
pm run build OK.
- Backend: pruebas dirigidas pasaron (	est_seo_and_limits, 	est_properties, 	est_auth, 	est_storage, 	est_legal, 	est_reliability). Suite completa pytest tests -q en ejecución de confirmación final (resultado pendiente en esta sesión).

**Notas/riesgos:**
- Texto legal deliberadamente genérico/orientativo: requiere revisión profesional antes de presentarlo como asesoramiento definitivo.
- La vista previa OG depende del endpoint /share/... en la API (Render); funciona con el keep-alive diurno ya configurado.
- Las miniaturas se generan para imágenes nuevas; las existentes siguen mostrando la imagen original por fallback.
