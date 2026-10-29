import http from "./client.js";

export const listReports = (params = {}) => {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") qs.set(k, v);
  });
  const q = qs.toString();
  return http.get(`/moderation/reports${q ? `?${q}` : ""}`);
};

export const updateReportStatus = (id, status) =>
  http.patch(`/moderation/reports/${id}/status`, { status });

export const finalizeProperty = (id) =>
  http.patch(`/properties/${id}/status`, { status: "finalizada" });