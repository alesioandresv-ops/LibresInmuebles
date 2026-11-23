import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { getAdminOverview } from "../api/admin.js";
import { Alert, Spinner } from "../components/Feedback.jsx";
import Moderation from "./Moderation.jsx";
import PaymentQueue from "./PaymentQueue.jsx";
import PublicationsAdmin from "../components/PublicationsAdmin.jsx";
import usePageTitle from "../hooks/usePageTitle.js";

const TABS = [
  { key: "publicaciones", label: "Publicaciones" },
  { key: "pagos", label: "Destacados" },
  { key: "reportes", label: "Reportes" },
];

export default function Admin() {
  usePageTitle("Panel de administración");
  const [params, setParams] = useSearchParams();
  const tab = TABS.some((t) => t.key === params.get("tab")) ? params.get("tab") : "publicaciones";
  const [overview, setOverview] = useState(null);
  const [error, setError] = useState(null);

  const loadOverview = useCallback(async () => {
    try {
      setOverview(await getAdminOverview());
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  function selectTab(key) {
    const next = new URLSearchParams(params);
    next.set("tab", key);
    setParams(next, { replace: true });
  }

  const cards = overview
    ? [
        { label: "Publicaciones por aprobar", value: overview.pending_publications, key: "publicaciones" },
        { label: "Destacados por verificar", value: overview.pending_payments, key: "pagos" },
        { label: "Reportes pendientes", value: overview.pending_reports, key: "reportes" },
        { label: "Destacados vigentes", value: overview.featured_active, key: "publicaciones" },
      ]
    : [];

  return (
    <div className="max-w-5xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-brand-900">Panel de administración</h1>
      <p className="text-gray-600 mt-1 mb-6">
        Aprobá publicaciones, verificá los pagos de destacados y gestioná reportes.
      </p>

      {error && <Alert kind="error">{error}</Alert>}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
        {overview ? (
          cards.map((c) => (
            <button
              key={c.label}
              onClick={() => selectTab(c.key)}
              className="text-left rounded-xl border border-gray-200 bg-white p-4 hover:border-brand-400 transition"
            >
              <span className="block text-2xl font-extrabold text-brand-900">{c.value}</span>
              <span className="block text-xs text-gray-500 mt-1">{c.label}</span>
            </button>
          ))
        ) : (
          <div className="col-span-2 lg:col-span-4 rounded-xl border border-gray-200 bg-white p-4">
            <Spinner />
          </div>
        )}
      </div>

      <div className="flex gap-2 mb-6 flex-wrap border-b border-gray-200 pb-3">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => selectTab(t.key)}
            className={`px-4 py-2 rounded-md text-sm font-semibold border ${
              tab === t.key
                ? "bg-brand-600 text-white border-brand-600"
                : "bg-white text-gray-600 border-gray-300 hover:border-brand-500"
            }`}
          >
            {t.label}
            {t.key === "publicaciones" && overview?.pending_publications > 0 && (
              <span className="ml-2 inline-flex min-w-5 items-center justify-center rounded-full bg-amber-500 px-1 text-[0.65rem] font-bold text-white">
                {overview.pending_publications}
              </span>
            )}
            {t.key === "pagos" && overview?.pending_payments > 0 && (
              <span className="ml-2 inline-flex min-w-5 items-center justify-center rounded-full bg-amber-500 px-1 text-[0.65rem] font-bold text-white">
                {overview.pending_payments}
              </span>
            )}
            {t.key === "reportes" && overview?.pending_reports > 0 && (
              <span className="ml-2 inline-flex min-w-5 items-center justify-center rounded-full bg-amber-500 px-1 text-[0.65rem] font-bold text-white">
                {overview.pending_reports}
              </span>
            )}
          </button>
        ))}
      </div>

      {tab === "publicaciones" && <PublicationsAdmin onChanged={loadOverview} />}
      {tab === "pagos" && <PaymentQueue embedded onChanged={loadOverview} />}
      {tab === "reportes" && <Moderation embedded onChanged={loadOverview} />}
    </div>
  );
}
