from datetime import datetime, timezone
from html import escape

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.models import Property
from app.models.enums import PropertyStatus, PublicationReviewStatus

router = APIRouter(tags=["seo"])


def _frontend_base() -> str:
    return get_settings().frontend_url.rstrip("/")


def _absolute_image(url: str | None, api_base: str, frontend_base: str) -> str | None:
    if not url:
        return None
    if url.startswith("http://") or url.startswith("https://"):
        return url
    if url.startswith("/"):
        # /uploads/... lo sirve la API; cualquier otra ruta relativa, el frontend
        return f"{api_base}{url}" if url.startswith("/uploads/") else f"{frontend_base}{url}"
    return url


@router.get("/sitemap.xml", include_in_schema=False)
def sitemap_xml(db: Session = Depends(get_db)) -> Response:
    base = _frontend_base()
    static = [
        (f"{base}/", "daily", "1.0"),
        (f"{base}/legal", "monthly", "0.7"),
        (f"{base}/registro", "monthly", "0.4"),
        (f"{base}/terminos", "yearly", "0.2"),
        (f"{base}/privacidad", "yearly", "0.2"),
    ]
    props = db.execute(
        select(Property.id, Property.updated_at, Property.created_at)
        .where(Property.review_status == PublicationReviewStatus.APPROVED)
        .where(Property.status.in_([PropertyStatus.AVAILABLE, PropertyStatus.NEGOTIATION]))
        .order_by(Property.updated_at.desc().nullslast(), Property.id.desc())
    ).all()

    urls = []
    for loc, changefreq, priority in static:
        urls.append(
            f"  <url><loc>{escape(loc)}</loc><changefreq>{changefreq}</changefreq><priority>{priority}</priority></url>"
        )
    for pid, updated_at, created_at in props:
        last = updated_at or created_at
        lastmod = ""
        if isinstance(last, datetime):
            dt = last if last.tzinfo else last.replace(tzinfo=timezone.utc)
            lastmod = f"<lastmod>{dt.date().isoformat()}</lastmod>"
        urls.append(
            f"  <url><loc>{escape(base)}/properties/{pid}</loc>{lastmod}<changefreq>weekly</changefreq><priority>0.8</priority></url>"
        )

    xml = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
        "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n"
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    return Response(content=xml, media_type="application/xml", headers={"Cache-Control": "public, max-age=900"})


@router.get("/share/properties/{property_id}", include_in_schema=False)
def share_property(property_id: int, request: Request, db: Session = Depends(get_db)) -> Response:
    base = _frontend_base()
    api_base = str(request.base_url).rstrip("/")
    prop = db.execute(
        select(Property)
        .options(selectinload(Property.images))
        .where(Property.id == property_id)
    ).scalar_one_or_none()

    target = f"{base}/properties/{property_id}"
    fallback_image = f"{base}/images/FondoLibreInmueble.png"
    if prop is None or prop.review_status != PublicationReviewStatus.APPROVED:
        html = _share_html(
            title="LibreInmuebles",
            description="Inmuebles en Paso de los Libres, dueño directo sin comisiones.",
            image=fallback_image,
            url=target,
            target=target,
        )
        return HTMLResponse(content=html, status_code=404)

    op = "Alquiler" if prop.operation_type.value == "alquiler" else "Venta"
    tipo = prop.property_type.value.replace("_", " ").capitalize()
    price = f"{prop.currency.value} {prop.price:,.0f}".replace(",", ".")
    title = f"{tipo} en {prop.neighborhood} - {op} {price} | LibreInmuebles"
    desc = f"Dueño directo en Paso de los Libres. {prop.title}. Sin comisiones ni inmobiliarias."
    primary = next((img for img in prop.images if img.is_primary), prop.images[0] if prop.images else None)
    image = _absolute_image(primary.url if primary else None, api_base, base) or fallback_image
    html = _share_html(title=title, description=desc, image=image, url=target, target=target)
    return HTMLResponse(content=html)


def _share_html(*, title: str, description: str, image: str, url: str, target: str) -> str:
    t = escape(title)
    d = escape(description)
    im = escape(image, quote=True)
    u = escape(url, quote=True)
    tgt = escape(target, quote=True)
    js_target = target.replace("\\", "\\\\").replace("'", "\\'")
    return f"""<!doctype html>
<html lang=\"es\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>{t}</title>
  <meta name=\"description\" content=\"{d}\" />
  <meta name=\"robots\" content=\"index,follow\" />
  <meta property=\"og:type\" content=\"article\" />
  <meta property=\"og:site_name\" content=\"LibreInmuebles\" />
  <meta property=\"og:title\" content=\"{t}\" />
  <meta property=\"og:description\" content=\"{d}\" />
  <meta property=\"og:image\" content=\"{im}\" />
  <meta property=\"og:url\" content=\"{u}\" />
  <meta property=\"og:locale\" content=\"es_AR\" />
  <meta name=\"twitter:card\" content=\"summary_large_image\" />
  <meta name=\"twitter:title\" content=\"{t}\" />
  <meta name=\"twitter:description\" content=\"{d}\" />
  <meta name=\"twitter:image\" content=\"{im}\" />
  <link rel=\"canonical\" href=\"{u}\" />
  <meta http-equiv=\"refresh\" content=\"0; url={tgt}\" />
</head>
<body>
  <p>Redirigiendo a <a href=\"{tgt}\">{t}</a>...</p>
  <script>location.replace('{js_target}');</script>
</body>
</html>"""
