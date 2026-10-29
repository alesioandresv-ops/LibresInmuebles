import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { declarePayment, getMyPayments, getPaymentConfig } from "../api/payments.js";
import { getMine } from "../api/properties.js";
import { Alert, Spinner } from "../components/Feedback.jsx";
import {
  formatDateTime,
  PAYMENT_KIND_LABELS,
  PAYMENT_STATUS_LABELS,
} from "../constants.js";
import { whatsappUrl } from "../lib/whatsapp.js";
import usePageTitle from "../hooks/usePageTitle.js";

const STATUS_STYLE = {
  pendiente: "bg-amber-50 text-amber-700 border-amber-200",
  aprobado: "bg-emerald-50 text-emerald-700 border-emerald-200",
  rechazado: "bg-gray-100 text-gray-600 border-gray-200",
};

export default function MyPayments() {
  usePageTitle("Mis pagos");
  const [searchParams] = useSearchParams();
  const preselectedProperty = searchParams.get("property") ?? "";
  const initialKind =
    preselectedProperty || searchParams.get("kind") === "destacado" ? "destacado" : "publicacion";
  const [config, setConfig] = useState(null);
  const [payments, setPayments] = useState([]);
  const [properties, setProperties] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [form, setForm] = useState({
    kind: initialKind,
    property_id: preselectedProperty,
    reference: "",
    paid_at: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [success, setSuccess] = useState(null);

  async function load() {
    setError(null);
    try {
      const [cfg, mine, myProps] = await Promise.all([
        getPaymentConfig(),
        getMyPayments(),
        getMine(),
      ]);
      setConfig(cfg);
      setPayments(mine);
      setProperties(myProps);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    try {
      const payload = {
        kind: form.kind,
        reference: form.reference,
        paid_at: form.paid_at ? new Date(form.paid_at).toISOString() : null,
      };
      if (form.kind === "destacado") {
        if (!form.property_id) {
          setError("Elegí qué publicación querés destacar.");
          setSubmitting(false);
          return;
        }
        payload.property_id = Number(form.property_id);
      }
      await declarePayment(payload);
      setSuccess(
        form.kind === "destacado"
          ? "Pago de destacado registrado. Cuando el equipo verifique la transferencia se activarán 30 días de destacado."
          : "Transferencia registrada. Cuando el equipo verifique el pago vas a poder publicar (y la publicación quedará pendiente de aprobación)."
      );
      setForm({ kind: form.kind, property_id: form.property_id, reference: "", paid_at: "" });
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setSubmitting(false);
    }
  }

  const fmtAmount = (a) => `$ ${Number(a).toLocaleString("es-AR")}`;

  const selectedProperty = properties.find((p) => String(p.id) === String(form.property_id));
  const concept =
    form.kind === "destacado"
      ? `destacado de "${selectedProperty?.title ?? "mi publicación"}"`
      : "publicación de un inmueble";
  const receiptText = `Hola, envío el comprobante de la transferencia por el ${concept} en LibreInmuebles.${
    form.reference ? ` Referencia: ${form.reference}.` : ""
  }`;
  const waHref = whatsappUrl(config?.whatsapp, receiptText);

  if (loading) return <Spinner />;

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-brand-900">Pagos</h1>
      <p className="text-gray-600 mt-1 mb-6">
        Para publicar necesitás abonar una única tarifa por propiedad. El destacado en el listado
        se abona por mes, opcionalmente.
      </p>

      {error && <Alert kind="error">{error}</Alert>}
      {success && <Alert kind="success">{success}</Alert>}

      {config && (
        <div className="bg-white rounded-xl border border-gray-200 p-5 mb-8">
          <h2 className="font-bold text-brand-900 mb-3">Datos para transferir</h2>
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-2 text-sm">
            {config.holder_name && (
              <div>
                <dt className="text-gray-500">Titular</dt>
                <dd className="font-medium text-gray-800">{config.holder_name}</dd>
              </div>
            )}
            {config.holder_cuil && (
              <div>
                <dt className="text-gray-500">CUIL</dt>
                <dd className="font-mono text-gray-800">{config.holder_cuil}</dd>
              </div>
            )}
            {config.alias && (
              <div>
                <dt className="text-gray-500">Alias</dt>
                <dd className="font-mono text-gray-800">{config.alias}</dd>
              </div>
            )}
            {config.cbu && (
              <div>
                <dt className="text-gray-500">CBU / CVU</dt>
                <dd className="font-mono break-all text-gray-800">{config.cbu}</dd>
              </div>
            )}
          </dl>
          <div className="mt-4 pt-4 border-t border-gray-100 grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
            <p>
              Publicación (pago único):{" "}
              <span className="font-bold text-brand-900">{fmtAmount(config.publication_price)}</span>
            </p>
            <p>
              Destacado (por mes):{" "}
              <span className="font-bold text-brand-900">
                {fmtAmount(config.featured_price_monthly)}
              </span>
            </p>
          </div>

          {waHref && (
            <div className="mt-4 rounded-lg bg-emerald-50 border border-emerald-200 p-4">
              <p className="text-sm text-emerald-900">
                Después de transferir, mandanos el comprobante por WhatsApp para agilizar la
                verificación.
              </p>
              <a
                href={waHref}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-3 inline-flex items-center gap-2 rounded-md bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700"
              >
                Enviar comprobante por WhatsApp
              </a>
            </div>
          )}
        </div>
      )}

      <form onSubmit={handleSubmit} className="bg-white rounded-xl border border-gray-200 p-5 mb-8">
        <h2 className="font-bold text-brand-900 mb-3">Declarar transferencia</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label htmlFor="kind" className="block text-sm text-gray-600 mb-1">
              Concepto
            </label>
            <select
              id="kind"
              value={form.kind}
              onChange={(e) =>
                setForm({
                  ...form,
                  kind: e.target.value,
                  property_id: e.target.value === "publicacion" ? "" : form.property_id,
                })
              }
              className="w-full border border-gray-300 rounded-md p-2 text-sm"
            >
              <option value="publicacion">Publicación (único)</option>
              <option value="destacado">Destacado (mensual)</option>
            </select>
          </div>
          {form.kind === "destacado" && (
            <div>
              <label htmlFor="property_id" className="block text-sm text-gray-600 mb-1">
                Publicación a destacar
              </label>
              <select
                id="property_id"
                value={form.property_id}
                onChange={(e) => setForm({ ...form, property_id: e.target.value })}
                required
                className="w-full border border-gray-300 rounded-md p-2 text-sm"
              >
                <option value="">Elegí una publicación…</option>
                {properties.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </select>
              {properties.length === 0 && (
                <p className="mt-1 text-xs text-amber-700">
                  Todavía no tenés publicaciones.{" "}
                  <Link to="/publicar" className="underline">
                    Publicá una primero
                  </Link>
                  .
                </p>
              )}
            </div>
          )}
          <div>
            <label htmlFor="reference" className="block text-sm text-gray-600 mb-1">
              Referencia de la transferencia
            </label>
            <input
              id="reference"
              value={form.reference}
              onChange={(e) => setForm({ ...form, reference: e.target.value })}
              placeholder="Ej: TRF-123456"
              minLength={4}
              maxLength={100}
              required
              className="w-full border border-gray-300 rounded-md p-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="paid_at" className="block text-sm text-gray-600 mb-1">
              Fecha de la transferencia
            </label>
            <input
              id="paid_at"
              type="datetime-local"
              value={form.paid_at}
              onChange={(e) => setForm({ ...form, paid_at: e.target.value })}
              className="w-full border border-gray-300 rounded-md p-2 text-sm"
            />
          </div>
        </div>
        <button
          type="submit"
          disabled={submitting}
          className="mt-4 px-5 py-2 rounded-md bg-brand-600 hover:bg-brand-700 disabled:opacity-40 text-white text-sm font-medium"
        >
          {submitting ? "Enviando…" : "Declarar pago"}
        </button>
      </form>

      <h2 className="font-bold text-brand-900 mb-3">Historial</h2>
      {payments.length === 0 ? (
        <div className="text-center py-10 text-gray-500 bg-white rounded-xl border border-gray-200">
          Todavía no declaraste ningún pago.
        </div>
      ) : (
        <div className="space-y-3">
          {payments.map((p) => (
            <div key={p.id} className="bg-white rounded-xl border border-gray-200 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-semibold text-brand-900">{PAYMENT_KIND_LABELS[p.kind]}</span>{" "}
                  <span className={`text-xs px-2 py-0.5 rounded-full border ${STATUS_STYLE[p.status]}`}>
                    {PAYMENT_STATUS_LABELS[p.status]}
                  </span>
                </div>
                <span className="text-sm font-medium text-gray-800">{fmtAmount(p.amount)}</span>
              </div>
              <p className="text-xs text-gray-500 mt-1">
                Referencia: <span className="font-mono">{p.reference}</span> · Declarado:{" "}
                {formatDateTime(p.created_at)}
                {p.review_note && <> · Nota del equipo: {p.review_note}</>}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
