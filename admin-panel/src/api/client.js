const API_BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");
const TOKEN_KEY = "admin_token";
const DEFAULT_TIMEOUT_MS = 75000;
const RETRYABLE_STATUSES = new Set([502, 503, 504]);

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

function sleep(ms) {
  return ms > 0 ? new Promise((resolve) => setTimeout(resolve, ms)) : Promise.resolve();
}

export async function apiFetch(
  path,
  { method = "GET", body, headers = {}, timeout = DEFAULT_TIMEOUT_MS, retries, retryDelayMs = 2000 } = {}
) {
  const maxRetries = retries ?? (method.toUpperCase() === "GET" ? 1 : 0);
  const payload = body !== undefined ? JSON.stringify(body) : undefined;

  for (let attempt = 0; attempt <= maxRetries; attempt += 1) {
    const token = getToken();
    const h = { ...headers };
    if (token) h.Authorization = `Bearer ${token}`;
    const options = { method, headers: h };
    if (payload !== undefined) {
      h["Content-Type"] = "application/json";
      options.body = payload;
    }
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeout);
    options.signal = controller.signal;

    let res;
    try {
      res = await fetch(`${API_BASE}${path}`, options);
    } catch (err) {
      clearTimeout(timer);
      const isTimeout = err?.name === "AbortError";
      const isNetwork = err instanceof TypeError || err?.name === "TypeError";
      if (isTimeout || isNetwork) {
        const message = isTimeout
          ? "El servidor está tardando en responder (puede estar arrancando tras unos minutos sin uso). Reintentá en un momento."
          : "No se pudo conectar con el servidor. Revisá tu conexión o esperá unos segundos si el servidor se está iniciando.";
        if (attempt < maxRetries) {
          await sleep(retryDelayMs);
          continue;
        }
        throw new ApiError(message, 0);
      }
      throw err;
    }
    clearTimeout(timer);

    if (res.status === 204) return null;

    let data = null;
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      try {
        data = await res.json();
      } catch {
        data = null;
      }
    }

    if (!res.ok) {
      const detail = data?.detail;
      let message;
      if (Array.isArray(detail)) {
        message = detail.map((d) => `${d.loc?.slice(1).join(".") || "campo"}: ${d.msg}`).join(" · ");
      } else if (typeof detail === "string" && detail.trim()) {
        message = detail;
      } else if (RETRYABLE_STATUSES.has(res.status)) {
        message = "El servidor está arrancando o no está disponible temporalmente. Reintentá en unos segundos.";
      } else {
        message = `Error ${res.status}`;
      }

      if (res.status === 401) {
        setToken(null);
        window.dispatchEvent(new CustomEvent("admin:unauthorized"));
      } else if (RETRYABLE_STATUSES.has(res.status) && attempt < maxRetries) {
        await sleep(retryDelayMs);
        continue;
      }
      throw new ApiError(message, res.status);
    }

    return data;
  }

  throw new ApiError("No se pudo completar la solicitud.", 0);
}

const http = {
  get: (p) => apiFetch(p),
  post: (p, b) => apiFetch(p, { method: "POST", body: b }),
  patch: (p, b) => apiFetch(p, { method: "PATCH", body: b }),
  delete: (p) => apiFetch(p, { method: "DELETE" }),
};

export default http;
