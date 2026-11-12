import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { deleteProperty, listProperties, reviewProperty, setFeatured, setPropertyStatus } from "../api/admin.js";
import {
  PROPERTY_STATUS_LABELS,
  PROPERTY_STATUS_OPTIONS,
  REVIEW_STATUS_LABELS,
  REVIEW_STATUS_STYLE,
  formatDateTime,
  formatPrice,
  isFeatured,
} from "../constants.js";

const TABS = [
  { value: "pending", label: "Pendientes" },
  { value: "approved", label: "Aprobadas" },
  { value: "rejected", label: "Rechazadas" },
  { value: "featured", label: "Destacadas" },
];

export default function Properties() {
  const [status, setStatus] = useState("pending");
  const [query, setQuery] = useState("");
  const [q, setQ] = useState("");
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [rejecting, setRejecting] = useState(null);
  const [note, setNote] = useState("");

  const load = useCallback(
    async (page = 1) => {
      setLoading(true);
      setError(null);
      try {
        const res = await listProperties({ status, search: q, page, limit: 20 });
        setData(res);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    },
    [status, q]
  );

  useEffect(() => {
    load(1);
  }, [load]);

  async function handleApprove(item) {
    setBusyId(item.id);
    setError(null);
    try {
      await reviewProperty(item.id, "approved", null);
      await load(data.page);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  async function confirmReject() {
    if (!rejecting) return;
    setBusyId(rejecting.id);
    setError(null);
    try {
      await reviewProperty(rejecting.id, "rejected", note || null);
      setRejecting(null);
      setNote("");
      await load(data.page);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  async function handleFeatured(item, featured) {
    setBusyId(item.id);
    setError(null);
    try {
      const updated = await setFeatured(item.id, featured);
      setData((d) => ({ ...d, items: d.items.map((p) => (p.id === updated.id ? updated : p)) }));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  async function handleStatusChange(item, newStatus) {
    if (!newStatus || newStatus === item.status) return;
    setBusyId(item.id);
    setError(null);
    try {
      const updated = await setPropertyStatus(item.id, newStatus);
      setData((d) => ({ ...d, items: d.items.map((p) => (p.id === updated.id ? updated : p)) }));
    } catch (e) {
      setError(e.message);
      await load(data.page);
    } finally {
      setBusyId(null);
    }
  }

  async function handleDelete(item) {
    if (!window.confirm(`¿Borrar publicación ${item.title}?`)) return;
    setBusyId(item.id);
    setError(null);
    try {
      await deleteProperty(item.id);
      await load(data.page);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  const API_BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold text-slate-900">Publicaciones</h1>
      {error && <div className="text-sm text-red-600 bg-red-50 border border-red-200 rounded p-2">{error}</div>}

      <div className="flex flex-wrap items-center gap-2">
        {TABS.map((t) => (
          <button
            key={t.value}
            onClick={() => setStatus(t.value)}
            className={`px-4 py-2 rounded-md text-sm font-medium border ${
              status === t.value ? "bg-blue-600 text-white border-blue-600" : "bg-white text-gray-600 border-gray-300 hover:border-blue-500"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          setQ(query.trim());
        }}
        className="flex gap-2"
      >
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Buscar por título o barrio…"
          className="flex-1 border border-gray-300 rounded-md px-3 py-2 text-sm"
        />
        <button type="submit" className="px-4 py-2 rounded-md border border-gray-300 text-sm hover:border-blue-500">
          Buscar
        </button>
      </form>

      {loading ? (
        <div>Cargando…</div>
      ) : data.items.length === 0 ? (
        <div className="text-center py-16 text-gray-500 bg-white rounded-xl border border-gray-200">No hay publicaciones para este filtro.</div>
      ) : (
        <div className="space-y-3">
          {data.items.map((p) => {
            const featured = isFeatured(p.featured_until);
            const imgUrl = p.primary_image_url ? (p.primary_image_url.startsWith("http") ? p.primary_image_url : `${API_BASE}${p.primary_image_url}`) : null;
            return (
              <div key={p.id} className="bg-white rounded-xl border border-gray-200 p-4">
                <div className="flex gap-4 flex-wrap sm:flex-nowrap">
                  <div className="h-24 w-32 shrink-0 overflow-hidden rounded-md border border-gray-200 bg-gray-100">
                    {imgUrl ? (
                      <img src={imgUrl} alt={p.title} className="h-full w-full object-cover" />
                    ) : (
                      <div className="grid h-full place-items-center text-xs text-gray-400">Sin foto</div>
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-slate-900">{p.title}</span>
                      <span className={`text-xs px-2 py-0.5 rounded-full border ${REVIEW_STATUS_STYLE[p.review_status]}`}>
                        {REVIEW_STATUS_LABELS[p.review_status]}
                      </span>
                      {featured && (
                        <span className="text-xs px-2 py-0.5 rounded-full border border-amber-200 bg-amber-50 text-amber-700">
                          ★ Destacada hasta {formatDateTime(p.featured_until)}
                        </span>
                      )}
                      <span className={`text-xs px-2 py-0.5 rounded-full border ${p.publication_paid ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-gray-200 bg-gray-50 text-gray-600"}`}>
                        {p.publication_paid ? "Pago acreditado" : "Sin pago acreditado"}
                      </span>
                      <span className="text-xs px-2 py-0.5 rounded-full border border-indigo-200 bg-indigo-50 text-indigo-700">
                        {PROPERTY_STATUS_LABELS[p.status] ?? p.status}
                      </span>
                    </div>
                    <p className="text-sm text-gray-600 mt-1">{formatPrice(p.currency, p.price)} · {p.neighborhood} · {p.address}</p>
                    <p className="text-sm text-gray-700 mt-1">
                      <span className="font-medium">{p.owner_name}</span> <span className="text-gray-500">({p.owner_email})</span>
                    </p>
                    <p className="text-xs text-gray-400 mt-1">Creada: {formatDateTime(p.created_at)}</p>
                    {p.review_note && <p className="text-xs text-red-600 mt-1">Motivo: {p.review_note}</p>}

                    <div className="flex flex-wrap items-center gap-2 mt-3">
                      <a
                        href={`${API_BASE}/properties/${p.id}`}
                        target="_blank"
                        rel="noreferrer"
                        className="px-3 py-1.5 rounded-md border border-gray-300 text-xs font-medium text-gray-600 hover:border-blue-500"
                      >
                        Ver
                      </a>
                      {p.review_status !== "aprobada" && (
                        <button disabled={busyId === p.id} onClick={() => handleApprove(p)} className="px-3 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-700 disabled:opacity-40 text-white text-xs font-medium">
                          ✓ Aprobar
                        </button>
                      )}
                      {p.review_status !== "rechazada" && (
                        <button disabled={busyId === p.id} onClick={() => { setNote(""); setRejecting(p); }} className="px-3 py-1.5 rounded-md bg-gray-200 hover:bg-gray-300 disabled:opacity-40 text-gray-700 text-xs font-medium">
                          ✕ Rechazar
                        </button>
                      )}
                      <button disabled={busyId === p.id} onClick={() => handleFeatured(p, !featured)} className={`px-3 py-1.5 rounded-md disabled:opacity-40 text-xs font-medium ${featured ? "border border-amber-300 bg-amber-50 text-amber-700 hover:bg-amber-100" : "bg-amber-500 hover:bg-amber-600 text-white"}`}>
                        {featured ? "Quitar destacado" : "★ Destacar"}
                      </button>
                      <select
                        value={p.status}
                        disabled={busyId === p.id}
                        onChange={(e) => handleStatusChange(p, e.target.value)}
                        className="px-2 py-1.5 rounded-md border border-gray-300 text-xs font-medium bg-white disabled:opacity-40"
                      >
                        {PROPERTY_STATUS_OPTIONS.map((o) => (
                          <option key={o.value} value={o.value}>
                            Estado: {o.label}
                          </option>
                        ))}
                      </select>
                      <button disabled={busyId === p.id} onClick={() => handleDelete(p)} className="px-3 py-1.5 rounded-md bg-red-600 hover:bg-red-700 disabled:opacity-40 text-white text-xs font-medium">
                        Borrar
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {data.total_pages > 1 && (
        <div className="flex items-center justify-center gap-4 mt-6">
          <button disabled={data.page <= 1} onClick={() => load(data.page - 1)} className="px-4 py-2 rounded-md border border-gray-300 text-sm disabled:opacity-40">
            ← Anterior
          </button>
          <span className="text-sm text-gray-600">Página {data.page} de {data.total_pages}</span>
          <button disabled={data.page >= data.total_pages} onClick={() => load(data.page + 1)} className="px-4 py-2 rounded-md border border-gray-300 text-sm disabled:opacity-40">
            Siguiente →
          </button>
        </div>
      )}

      {rejecting && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl p-6 max-w-md w-full">
            <h3 className="text-lg font-bold text-slate-900 mb-2">Rechazar publicación</h3>
            <p className="text-sm text-gray-600 mb-3"><strong>{rejecting.title}</strong></p>
            <textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} placeholder="Motivo del rechazo" className="w-full border border-gray-300 rounded-md p-2 text-sm h-24" />
            <div className="flex justify-end gap-2 mt-4">
              <button onClick={() => setRejecting(null)} className="px-4 py-2 rounded-md border border-gray-300 text-sm">Cancelar</button>
              <button disabled={busyId !== null} onClick={confirmReject} className="px-4 py-2 rounded-md bg-red-600 hover:bg-red-700 text-white text-sm font-medium disabled:opacity-40">
                Rechazar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}