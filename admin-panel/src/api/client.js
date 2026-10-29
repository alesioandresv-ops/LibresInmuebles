const API_BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");
const TOKEN_KEY = "admin_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export async function apiFetch(path, { method = "GET", body, headers = {}, timeout = 40000 } = {}) {
  const token = getToken();
  const h = { ...headers };
  if (token) h.Authorization = `Bearer ${token}`;
  const options = { method, headers: h };
  if (body !== undefined) {
    h["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  options.signal = controller.signal;
  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, options);
  } catch (err) {
    clearTimeout(timer);
    if (err?.name === "AbortError") throw new ApiError("Timeout", 0);
    throw err;
  }
  clearTimeout(timer);
  if (res.status === 204) return null;
  let data = null;
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) data = await res.json();
  if (!res.ok) {
    const detail = data?.detail;
    let message = `Error ${res.status}`;
    if (Array.isArray(detail)) message = detail.map((d) => `${d.loc?.slice(1).join(".") || "campo"}: ${d.msg}`).join(" · ");
    else if (typeof detail === "string") message = detail;
    if (res.status === 401) {
      setToken(null);
      window.dispatchEvent(new CustomEvent("admin:unauthorized"));
    }
    throw new ApiError(message, res.status);
  }
  return data;
}

const http = {
  get: (p) => apiFetch(p),
  post: (p, b) => apiFetch(p, { method: "POST", body: b }),
  patch: (p, b) => apiFetch(p, { method: "PATCH", body: b }),
  delete: (p) => apiFetch(p, { method: "DELETE" }),
};

export default http;