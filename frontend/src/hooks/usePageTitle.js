import { useEffect } from "react";

const SITE = "https://libres-inmuebles.vercel.app";
const DEFAULT_DESC =
  "Inmuebles en Paso de los Libres publicados por dueños directos. Alquiler y venta sin inmobiliarias ni comisiones.";

function upsertMeta(attr, key, value) {
  if (!value) return;
  let el = document.head.querySelector(`meta[${attr}="${key}"]`);
  if (!el) {
    el = document.createElement("meta");
    el.setAttribute(attr, key);
    document.head.appendChild(el);
  }
  el.setAttribute("content", value);
}

function upsertLink(rel, href) {
  let el = document.head.querySelector(`link[rel="${rel}"]`);
  if (!el) {
    el = document.createElement("link");
    el.setAttribute("rel", rel);
    document.head.appendChild(el);
  }
  el.setAttribute("href", href);
}

export default function usePageTitle(title, options = {}) {
  const { description = DEFAULT_DESC, canonicalPath } = options;
  useEffect(() => {
    const previous = document.title;
    const fullTitle = title ? `${title} · LibreInmuebles` : "LibreInmuebles";
    document.title = fullTitle;

    const path = canonicalPath ?? window.location.pathname;
    const canonical = path.startsWith("http") ? path : `${SITE}${path === "/" ? "/" : path}`;
    upsertLink("canonical", canonical);
    upsertMeta("name", "description", description);
    upsertMeta("property", "og:title", fullTitle);
    upsertMeta("property", "og:description", description);
    upsertMeta("property", "og:url", canonical);
    upsertMeta("name", "twitter:title", fullTitle);
    upsertMeta("name", "twitter:description", description);

    return () => {
      document.title = previous;
    };
  }, [title, description, canonicalPath]);
}