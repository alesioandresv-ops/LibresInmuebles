import http from "./client.js";

export const listPayments = (params = {}) => {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") qs.set(k, v);
  });
  const q = qs.toString();
  return http.get(`/payments${q ? `?${q}` : ""}`);
};

export const reviewPayment = (id, approve, note) =>
  http.patch(`/payments/${id}/review`, { approve, note: note || null });