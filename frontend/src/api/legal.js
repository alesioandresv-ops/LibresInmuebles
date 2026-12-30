import { apiFetch, assetUrl } from "./client.js";

export function getLegalTemplates() {
  return apiFetch("/legal/templates");
}

export function templateDownloadUrl(slug) {
  // Apunta a la API (no al dominio de la SPA en Vercel, cuyo rewrite `/(.*)`
  // devolvería index.html en lugar del archivo descargable).
  return assetUrl(`/legal/templates/${slug}/download`);
}
