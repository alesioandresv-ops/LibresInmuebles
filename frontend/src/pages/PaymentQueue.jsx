import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listPayments, reviewPayment } from "../api/payments.js";
import { Alert, Spinner } from "../components/Feedback.jsx";
import { formatDateTime, PAYMENT_KIND_LABELS, PAYMENT_STATUS_LABELS } from "../constants.js";
import usePageTitle from "../hooks/usePageTitle.js";

const STATUS_STYLE = {
  pendiente: "bg-amber-50 text-amber-700 border-amber-200",
  aprobado: "bg-emerald-50 text-emerald-700 border-emerald-200",
  rechazado: "bg-gray-100 text-gray-600 border-gray-200",
};

const TABS = [
  { value: "pendiente", label: "Pendientes" },
  { value: "aprobado", label: "Aprobados" },
  { value: "rechazado", label: "Rechazados" },
];

export default function PaymentQueue({ embedded = false, onChanged }) {
  usePageTitle(embedded ? "Pagos" : "Cola de pagos");
  const [status, setStatus] = useState("pendiente");
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [note, setNote] = useState("");
  const [reviewing, setReviewing] = useState(null); // {id, approve}

  const load = useCallback(
    async (page = 1) => {
      setLoading(true);
      setError(null);
      try {
        const res = await listPayments({ status, page, limit: 20 });
        setData(res);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    },
    [status]
  );

  useEffect(() => {
    load(1);
  }, [load]);

  function openReview(payment, approve) {
    setNote("");
    setReviewing({ id: payment.id, approve, kind: payment.kind });
  }

  async function confirmReview() {
    if (!reviewing) return;
    setBusyId(reviewing.id);
    setError(null);
    try {
      const updated = await reviewPayment(reviewing.id, reviewing.approve, note || null);
      setData((d) => ({
        ...d,
        items: d.items
          .map((p) => (p.id === updated.id ? updated : p))
          .filter((p) => p.status === status),
      }));
      setReviewing(null);
      onChanged?.();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  const fmtAmount = (a) => `$ ${Number(a).toLocaleString("es-AR")}`;

  return (
    <div className={embedded ? "space-y-5" : "max-w-4xl mx-auto px-4 py-8"}>
      <div>
        <h2 className={embedded ? "text-lg font-bold text-brand-900" : "text-2xl font-bold text-brand-900"}>
          Pagos declarados
        </h2>
        <p className="text-gray-600 mt-1 mb-2 text-sm">
          Verificá las transferencias de <strong>destacados</strong>: al aprobarlas se activan o
          renuevan 30 días de visibilidad prioritaria. Publicar es gratis; los pagos de publicación
          que aparezcan son registros históricos.
        </p>
      </div>

      <div className="flex gap-2 mb-6 flex-wrap">
        {TABS.map((t) => (
          <button
            key={t.value}
            onClick={() => setStatus(t.value)}
            className={`px-4 py-2 rounded-md text-sm font-medium border ${
              status === t.value
                ? "bg-brand-600 text-white border-brand-600"
                : "bg-white text-gray-600 border-gray-300 hover:border-brand-500"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {error && <Alert kind="error">{error}</Alert>}

      {loading ? (
        <Spinner />
      ) : data.items.length === 0 ? (
        <div className="text-center py-16 text-gray-500">No hay pagos {status}.</div>
      ) : (
        <>
          <div className="space-y-3">
            {data.items.map((p) => (
              <div key={p.id} className="bg-white rounded-xl border border-gray-200 p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-brand-900">
                        {PAYMENT_KIND_LABELS[p.kind]}
                      </span>
                      <span className={`text-xs px-2 py-0.5 rounded-full border ${STATUS_STYLE[p.status]}`}>
                        {PAYMENT_STATUS_LABELS[p.status]}
                      </span>
                      <span className="text-sm font-medium text-gray-800">{fmtAmount(p.amount)}</span>
                    </div>
                    <p className="text-sm text-gray-500 mt-1">
                      {p.property_title ? (
                        <Link to={`/properties/${p.property_id}`} className="hover:underline text-brand-700">
                          {p.property_title}
                        </Link>
                      ) : (
                        "Pago de publicación histórico (sin propiedad asociada)"
                      )}
                    </p>
                    <p className="text-sm mt-1 text-gray-700">
                      <span className="font-medium">{p.payer_name}</span>{" "}
                      <span className="text-gray-500">({p.payer_email})</span>
                    </p>
                    <p className="text-xs text-gray-500 mt-1">
                      Referencia: <span className="font-mono">{p.reference}</span>
                      {p.paid_at && <> · Transferido: {formatDateTime(p.paid_at)}</>}
                    </p>
                    {p.review_note && (
                      <p className="text-xs text-gray-400 mt-1">Nota: {p.review_note}</p>
                    )}
                    {p.reviewer_email && (
                      <p className="text-xs text-gray-400">Revisado por {p.reviewer_email}</p>
                    )}
                  </div>

                  {p.status === "pendiente" && (
                    <div className="flex gap-2 shrink-0">
                      <button
                        disabled={busyId === p.id}
                        onClick={() => openReview(p, true)}
                        className="px-3 py-1.5 rounded-md bg-emerald-600 hover:bg-emerald-700 disabled:opacity-40 text-white text-xs font-medium"
                      >
                        Aprobar pago
                      </button>
                      <button
                        disabled={busyId === p.id}
                        onClick={() => openReview(p, false)}
                        className="px-3 py-1.5 rounded-md bg-gray-200 hover:bg-gray-300 disabled:opacity-40 text-gray-700 text-xs font-medium"
                      >
                        Rechazar
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          {data.total_pages > 1 && (
            <div className="flex items-center justify-center gap-4 mt-8">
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
        </>
      )}

      {reviewing && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl p-6 max-w-md w-full">
            <h2 className="text-lg font-bold text-brand-900 mb-2">
              {reviewing.approve
                ? `Aprobar pago de ${reviewing.kind === "destacado" ? "destacado" : "publicación"}`
                : "Rechazar pago"}
            </h2>
            <p className="text-sm text-gray-600 mb-3">
              {reviewing.approve
                ? reviewing.kind === "destacado"
                  ? "Confirmá que la transferencia figura en la cuenta. Se activarán 30 días de destacado."
                  : "Confirmá que la transferencia figura en la cuenta. El dueño podrá publicar una propiedad."
                : "Contale al propietario por qué se rechazó (opcional)."}
            </p>
            <textarea
              value={note}
              onChange={(e) => setNote(e.target.value)}
              maxLength={500}
              placeholder="Nota (opcional)"
              className="w-full border border-gray-300 rounded-md p-2 text-sm h-24"
            />
            <div className="flex justify-end gap-2 mt-4">
              <button
                onClick={() => setReviewing(null)}
                className="px-4 py-2 rounded-md border border-gray-300 text-sm text-gray-600 hover:border-gray-400"
              >
                Cancelar
              </button>
              <button
                disabled={busyId !== null}
                onClick={confirmReview}
                className={`px-4 py-2 rounded-md text-white text-sm font-medium disabled:opacity-40 ${
                  reviewing.approve ? "bg-emerald-600 hover:bg-emerald-700" : "bg-gray-600 hover:bg-gray-700"
                }`}
              >
                Confirmar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
