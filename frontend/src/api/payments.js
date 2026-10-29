import { apiFetch } from "./client.js";

// Datos de la cuenta para transferir y precios vigentes (endpoint público).
export function getPaymentConfig() {
  return apiFetch("/payments/config");
}

// El dueño declara una transferencia (publicación o destacado mensual).
export function declarePayment(payload) {
  return apiFetch("/payments", { method: "POST", body: payload });
}

export function getMyPayments() {
  return apiFetch("/payments/mine");
}

// Cola de pagos para staff: ?status=pendiente&page=1&limit=20
export function listPayments(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") qs.set(k, v);
  });
  const query = qs.toString();
  return apiFetch(`/payments${query ? `?${query}` : ""}`);
}

export function reviewPayment(id, approve, note) {
  return apiFetch(`/payments/${id}/review`, { method: "PATCH", body: { approve, note } });
}
