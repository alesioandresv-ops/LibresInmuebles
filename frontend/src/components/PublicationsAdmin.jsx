import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listAdminProperties, reviewProperty, setPropertyFeatured } from "../api/admin.js";
import { assetUrl } from "../api/client.js";
import { Alert, Spinner } from "../components/Feedback.jsx";
import {
  formatDateTime,
  formatPrice,
  isFeatured,
  REVIEW_STATUS_LABELS,
  REVIEW_STATUS_STYLE,
} from "../constants.js";

const TABS = [
  { value: "pendiente", label: "Pendientes" },
  { value: "aprobada", label: "Aprobadas" },
  { value: "rechazada", label: "Rechazadas" },
  { value: "", label: "Todas" },
];

export default function PublicationsAdmin({ onChanged }) {
  const [reviewStatus, setReviewStatus] = useState("pendiente");
  const [featuredOnly, setFeaturedOnly] = useState(false);
  const [query, setQuery] = useState("");
  const [q, setQ] = useState("");
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [rejecting, setRejecting] = useState(null); // publicación a rechazar
  const [note, setNote] = useState("");

  const load = useCallback(
    async (page = 1) => {
      setLoading(true);
      setError(null);
      try {
        const res = await listAdminProperties({
          review_status: reviewStatus,
          featured_only: featuredOnly ? "true" : "",
          q,
          page,
          limit: 20,
        });
        setData(res);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    },
    [reviewStatus, featuredOnly, q]
  );

  useEffect(() => {
    load(1);
  }, [load]);

  async function handleApprove(item) {
    setBusyId(item.id);
    setError(null);
    try {
      await reviewProperty(item.id, true, null);
      await load(data.page);
      onChanged?.();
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
      await reviewProperty(rejecting.id, false, note || null);
      setRejecting(null);
      setNote("");
      await load(data.page);
      onChanged?.();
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
      const updated = await setPropertyFeatured(item.id, featured);
      setData((d) => ({
        ...d,
        items: d.items.map((p) => (p.id === updated.id ? updated : p)),
      }));
      onChanged?.();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold text-brand-900">Publicaciones</h2>
        <p className="text-sm text-gray-600 mt-1">
          Aprobá el contenido de cada publicación. <strong>Destacar</strong> es independiente: hace
          que aparezca primero en el listado durante 30 días.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {TABS.map((t) => (
          <button
            key={t.value || "todas"}
            onClick={() => setReviewStatus(t.value)}
            className={`px-4 py-2 rounded-md text-sm font-medium border ${
              reviewStatus === t.value
                ? "bg-brand-600 text-white border-brand-600"
                : "bg-white text-gray-600 border-gray-300 hover:border-brand-500"
            }`}
          >
            {t.label}
          </button>
        ))}
        <label className="ml-auto flex items-center gap-2 text-sm text-gray-600">
          <input
            type="checkbox"
            checked={featuredOnly}
            onChange={(e) => setFeaturedOnly(e.target.checked)}
            className="w-4 h-4 text-brand-600"
          />
          Solo destacadas
        </label>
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
        <button type="submit" className="px-4 py-2 rounded-md border border-gray-300 text-sm hover:border-brand-500">
          Buscar
        </button>
      </form>

      {error && <Alert kind="error">{error}</Alert>}

      {loading ? (
        <Spinner />
      ) : data.items.length === 0 ? (
        <div className="text-center py-16 text-gray-500 bg-white rounded-xl border border-gray-200">
          No hay publicaciones para este filtro.
        </div>
      ) : (
        <div className="space-y-3">
          {data.items.map((p) => {
            const featured = isFeatured(p.featured_until);
            return (
              <div key={p.id} className="bg-white rounded-xl border border-gray-200 p-4">
                <div className="flex gap-4 flex-wrap sm:flex-nowrap">
                  <div className="h-24 w-32 shrink-0 overflow-hidden rounded-md border border-gray-200 bg-gray-100">
                    {p.primary_image_url ? (
                      <img
                        src={assetUrl(p.primary_image_url)}
                        alt={p.title}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <div className="grid h-full place-items-center text-xs text-gray-400">Sin foto</div>
                    )}
                  </div>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/properties/${p.id}`}
                        className="font-semibold text-brand-900 hover:underline"
                      >
                        {p.title}
                      </Link>
                      <span
                        className={`text-xs px-2 py-0.5 rounded-full border ${REVIEW_STATUS_STYLE[p.review_status]}`}
                      >
                        {REVIEW_STATUS_LABELS[p.review_status]}
                      </span>
                      {featured && (
                        <span className="text-xs px-2 py-0.5 rounded-full border border-amber-200 bg-amber-50 text-amber-700">
                          ★ Destacada hasta {formatDateTime(p.featured_until)}
                        </span>
                      )}
                      <span
                        className={`text-xs px-2 py-0.5 rounded-full border ${
                          p.publication_paid
                            ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                            : "border-gray-200 bg-gray-50 text-gray-600"
                        }`}
                      >
                        {p.publication_paid ? "Pago acreditado" : "Sin pago acreditado"}
                      </span>
                    </div>

                    <p className="text-sm text-gray-600 mt-1">
                      {formatPrice(p.currency, p.price)} · {p.neighborhood} · {p.address}
                    </p>
                    <p className="text-sm text-gray-700 mt-1">
                      <span className="font-medium">{p.owner_name}</span>{" "}
                      <span className="text-gray-500">({p.owner_email})</span>
                    </p>
                    <p className="text-xs text-gray-400 mt-1">
                      Creada: {formatDateTime(p.created_at)}
                    </p>
                    {p.review_note && (
                      <p className="text-xs text-red-600 mt-1">Motivo del rechazo: {p.review_note}</p>
                    )}

                    <div className="flex flex-wrap items-center gap-2 mt-3">
                      <Link
                        to={`/properties/${p.id}`}
                        className="px-3 py-1.5 rounded-md border border-gray-300 text-xs font-medium text-gray-600 hover:border-brand-500"
                      >
                        Ver
                      </Link>

                      {p.review_status !== "aprobada" && (
                        <button
                          disabled={busyId === p.id}
                          onClick={() => handleApprove(p)}
                          className="px-3 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-700 disabled:opacity-40 text-white text-xs font-medium"
                        >
                          ✓ Aprobar publicación
                        </button>
                      )}
                      {p.review_status !== "rechazada" && (
                        <button
                          disabled={busyId === p.id}
                          onClick={() => {
                            setNote("");
                            setRejecting(p);
                          }}
                          className="px-3 py-1.5 rounded-md bg-gray-200 hover:bg-gray-300 disabled:opacity-40 text-gray-700 text-xs font-medium"
                        >
                          ✕ Rechazar
                        </button>
                      )}

                      <button
                        disabled={busyId === p.id}
                        onClick={() => handleFeatured(p, !featured)}
                        className={`px-3 py-1.5 rounded-md disabled:opacity-40 text-xs font-medium ${
                          featured
                            ? "border border-amber-300 bg-amber-50 text-amber-700 hover:bg-amber-100"
                            : "bg-amber-500 hover:bg-amber-600 text-white"
                        }`}
                      >
                        {featured ? "Quitar destacado" : "★ Destacar 30 días"}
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
          <button
            disabled={data.page <= 1}
            onClick={() => load(data.page - 1)}
            className="px-4 py-2 rounded-md border border-gray-300 text-sm disabled:opacity-40 hover:border-brand-500"
          >
            ← Anterior
          </button>
          <span className="text-sm text-gray-600">
            Página {data.page} de {data.total_pages}
          </span>
          <button
            disabled={data.page >= data.total_pages}
            onClick={() => load(data.page + 1)}
            className="px-4 py-2 rounded-md border border-gray-300 text-sm disabled:opacity-40 hover:border-brand-500"
          >
            Siguiente →
          </button>
        </div>
      )}

      {rejecting && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl p-6 max-w-md w-full">
            <h3 className="text-lg font-bold text-brand-900 mb-2">Rechazar publicación</h3>
            <p className="text-sm text-gray-600 mb-3">
              <strong>{rejecting.title}</strong> dejará de ser visible para el público. El dueño
              podrá corregirla y volverá a la cola de revisión. El crédito de publicación se
              devuelve automáticamente.
            </p>
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              maxLength={500}
              placeholder="Motivo del rechazo (se muestra al dueño)"
              className="w-full border border-gray-300 rounded-md p-2 text-sm h-24"
            />
            <div className="flex justify-end gap-2 mt-4">
              <button
                onClick={() => setRejecting(null)}
                className="px-4 py-2 rounded-md border border-gray-300 text-sm text-gray-600 hover:border-gray-400"
              >
                Cancelar
              </button>
              <button
                disabled={busyId !== null}
                onClick={confirmReject}
                className="px-4 py-2 rounded-md bg-red-600 hover:bg-red-700 text-white text-sm font-medium disabled:opacity-40"
              >
                Rechazar publicación
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
