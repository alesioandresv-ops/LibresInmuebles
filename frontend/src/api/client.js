const TOKEN_KEY = "libreinmuebles_token";
const API_BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");
const DEFAULT_TIMEOUT_MS = 75000;
const RETRYABLE_STATUSES = new Set([502, 503, 504]);

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export function apiBase() {
  return API_BASE;
}

export function assetUrl(path) {
  if (!path) return null;
  if (/^https?:\/\//.test(path)) return path;
  return `${API_BASE}${path}`;
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export function authHeaders() {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

function formatDetail(detail) {
  if (Array.isArray(detail)) {
    return detail.map((d) => `${d.loc?.slice(1).join(".") || "campo"}: ${d.msg}`).join(" · ");
  }
  return typeof detail === "string" && detail.trim() ? detail : null;
}

function sleep(ms) {
  return ms > 0 ? new Promise((resolve) => setTimeout(resolve, ms)) : Promise.resolve();
}

export async function apiFetch(
  path,
  { method = "GET", body, headers = {}, timeout = DEFAULT_TIMEOUT_MS, retries, retryDelayMs = 2500 } = {}
) {
  // Solo reintentamos automáticamente lecturas (GET): un POST/PUT reintentado a
  // ciegas tras un timeout podría duplicar publicaciones o mensajes en el server.
  const maxRetries = retries ?? (method.toUpperCase() === "GET" ? 1 : 0);
  const serializedBody =
    body !== undefined
      ? body instanceof FormData
        ? body
        : JSON.stringify(body)
      : undefined;

  let lastError = null;

  for (let attempt = 0; attempt <= maxRetries; attempt += 1) {
    const options = {
      method,
      headers: { ...authHeaders(), ...headers },
    };
    if (serializedBody !== undefined) {
      if (serializedBody instanceof FormData) {
        options.body = serializedBody;
      } else {
        options.headers["Content-Type"] = "application/json";
        options.body = serializedBody;
      }
    }

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeout);
    options.signal = controller.signal;

    let res;
    try {
      res = await fetch(`${API_BASE}${path}`, options);
    } catch (err) {
      const isTimeout = err?.name === "AbortError";
      const isNetwork = err instanceof TypeError || err?.name === "TypeError";
      if (isTimeout || isNetwork) {
        lastError = isTimeout
          ? new ApiError(
              "El servidor está tardando en responder (puede estar arrancando). Reintentá en un momento.",
              0
            )
          : new ApiError(
              "No se pudo conectar con el servidor (puede estar arrancando o sin conexión). Revisá tu conexión y reintentá en unos segundos.",
              0
            );
        if (attempt < maxRetries) {
          await sleep(retryDelayMs);
          continue;
        }
        throw lastError;
      }
      throw err;
    } finally {
      clearTimeout(timer);
    }

    if (res.status === 204) return null;

    let data = null;
    const contentType = res.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      try {
        data = await res.json();
      } catch {
        data = null; // body truncado o HTML disfrazado de JSON (p. ej. gateway 503)
      }
    }

    if (!res.ok) {
      const detailMessage = formatDetail(data?.detail);
      let message;
      if (detailMessage) {
        message = detailMessage;
      } else if (RETRYABLE_STATUSES.has(res.status)) {
        message =
          "El servidor está arrancando o no está disponible temporalmente. Reintentá en unos segundos.";
      } else {
        message = `Error ${res.status}`;
      }

      if (res.status === 401) {
        setToken(null);
        window.dispatchEvent(new CustomEvent("auth:unauthorized"));
      } else if (RETRYABLE_STATUSES.has(res.status) && attempt < maxRetries) {
        await sleep(retryDelayMs);
        continue;
      }
      throw new ApiError(message, res.status);
    }

    return data;
  }

  throw lastError ?? new ApiError("No se pudo completar la solicitud.", 0);
}
