import http from "./client.js";

export const login = (email, password) =>
  http.post("/api/admin/login", { email, password });

export const getStats = () => http.get("/api/admin/stats");

export const listUsers = (params = {}) => {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") qs.set(k, v);
  });
  const q = qs.toString();
  return http.get(`/api/admin/users${q ? `?${q}` : ""}`);
};

export const updateUser = (id, data) => http.patch(`/api/admin/users/${id}`, data);

export const deleteUser = (id) => http.delete(`/api/admin/users/${id}`);

export const resetPassword = (id, newPassword) =>
  http.post(`/api/admin/users/${id}/reset-password`, { new_password: newPassword });

export const listProperties = (params = {}) => {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") qs.set(k, v);
  });
  const q = qs.toString();
  return http.get(`/api/admin/properties${q ? `?${q}` : ""}`);
};

export const reviewProperty = (id, status, note) =>
  http.patch(`/api/admin/properties/${id}/review`, { status, note: note || null });

export const setFeatured = (id, isFeatured, days = 30) =>
  http.patch(`/api/admin/properties/${id}/featured`, { is_featured: isFeatured, days });

export const setPropertyStatus = (id, status) =>
  http.patch(`/api/admin/properties/${id}/status`, { status });

export const deleteProperty = (id) => http.delete(`/api/admin/properties/${id}`);