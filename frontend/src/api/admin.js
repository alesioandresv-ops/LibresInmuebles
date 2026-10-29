import { apiFetch } from "./client.js";

// Panel de administración (requiere is_staff).

export function getAdminOverview() {
  return apiFetch("/admin/overview");
}

export function listAdminProperties(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") qs.set(k, v);
  });
  const query = qs.toString();
  return apiFetch(`/admin/properties${query ? `?${query}` : ""}`);
}

export function reviewProperty(id, approve, note) {
  return apiFetch(`/admin/properties/${id}/review`, {
    method: "PATCH",
    body: { approve, note: note || null },
  });
}

export function setPropertyFeatured(id, featured, days = 30) {
  return apiFetch(`/admin/properties/${id}/featured`, {
    method: "PATCH",
    body: { featured, days },
  });
}
