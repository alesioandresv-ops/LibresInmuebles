import { useEffect, useState } from "react";
import { Alert, Spinner } from "../components/Feedback.jsx";
import { getLegalTemplates, templateDownloadUrl } from "../api/legal.js";
import usePageTitle from "../hooks/usePageTitle.js";

export default function Legal() {
  usePageTitle("Modelos de contratos y guías", {
    description:
      "Modelos orientativos para alquilar o vender directo en Paso de los Libres: contratos, recibos y checklist anti-estafa. No reemplazan asesoramiento legal.",
    canonicalPath: "/legal",
  });
  const [templates, setTemplates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    getLegalTemplates()
      .then((res) => {
        if (!cancelled) setTemplates(res.templates);
      })
      .catch((e) => {
        if (!cancelled) setError(e.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="max-w-4xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-brand-900">Herramientas legales</h1>
      <p className="text-gray-600 mt-1 mb-6">
        Plantillas modelo para acuerdos entre particulares. Son editables y sirven como punto de partida.
      </p>

      <div className="bg-amber-50 border border-amber-200 text-amber-800 rounded-xl p-4 mb-6 text-sm space-y-2">
        <p>
          <strong>Importante:</strong> estos documentos son <strong>orientativos</strong> y no
          constituyen asesoramiento jurídico ni reemplazan la revisión de un abogado o escribano.
        </p>
        <p>
          Antes de firmar o entregar dinero, verificá la <strong>normativa vigente</strong> al momento de usar
          el modelo y la situación real del inmueble (titularidad, deudas e inhibiciones). La plataforma no
          intermedia ni garantiza operaciones.
        </p>
      </div>

      {error && <Alert kind="error">{error}</Alert>}

      {loading ? (
        <Spinner />
      ) : (
        <div className="space-y-4">
          {templates.map((t) => (
            <div
              key={t.slug}
              className="bg-white rounded-xl border border-gray-200 p-5 flex flex-col sm:flex-row sm:items-center gap-4"
            >
              <div className="flex-1">
                <h2 className="font-semibold text-gray-800">{t.title}</h2>
                <p className="text-sm text-gray-500 mt-1">{t.description}</p>
              </div>
              <div className="flex gap-2 shrink-0">
                <a
                  href={templateDownloadUrl(t.slug)}
                  download
                  className="inline-flex items-center gap-2 bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium px-4 py-2 rounded-md"
                >
                  Descargar (.doc)
                </a>
              </div>
            </div>
          ))}
          <p className="text-xs text-gray-400 pt-2">
            Los documentos se descargan en formato .doc (compatible con Word y LibreOffice). También podés
            abrirlos y guardarlos como PDF. Cada archivo incluye el mismo aviso legal orientativo.
          </p>
        </div>
      )}
    </div>
  );
}