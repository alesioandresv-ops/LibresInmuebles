import { useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { ApiError } from "../api/client.js";
import { Alert } from "../components/Feedback.jsx";
import usePageTitle from "../hooks/usePageTitle.js";

const EMAIL_RE =
  /^[a-zA-Z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-zA-Z0-9!#$%&'*+/=?^_`{|}~-]+)*@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$/;
const MIN_PASSWORD = 8;

const initialState = {
  email: "",
  password: "",
  first_name: "",
  last_name: "",
  phone: "",
  whatsapp: "",
  role: "buscador",
  declaration_titular: false,
  has_title_or_authorization: false,
};

const inputCls =
  "w-full rounded-md border border-gray-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500";
const invalidInputCls =
  "w-full rounded-md border border-red-400 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-red-400";

export default function Register() {
  usePageTitle("Crear cuenta");
  const { register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const intentWhatsapp = location.state?.intent === "whatsapp";
  const [form, setForm] = useState(initialState);
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  function set(field) {
    return (e) => setForm((f) => ({ ...f, [field]: e.target.value }));
  }

  const validation = useMemo(() => {
    const email = form.email.trim();
    return {
      emailValid: EMAIL_RE.test(email),
      emailObvious: email.includes("@"),
      passwordValid: form.password.length >= MIN_PASSWORD,
    };
  }, [form.email, form.password]);

  const isOwner = form.role === "propietario";
  const acceptedDeclaration = form.declaration_titular;
  const canSubmit =
    acceptedTerms &&
    validation.emailValid &&
    validation.passwordValid &&
    form.first_name.trim().length > 0 &&
    form.last_name.trim().length > 0 &&
    (!isOwner || form.phone.trim().length > 0) &&
    (!isOwner || (acceptedDeclaration && form.has_title_or_authorization));

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await register({
        ...form,
        email: form.email.trim(),
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
        phone: form.phone.trim(),
        whatsapp: form.whatsapp.trim() || null,
        declaration_titular: isOwner ? acceptedDeclaration : false,
        has_title_or_authorization: isOwner ? form.has_title_or_authorization : false,
      });
      navigate(location.state?.from ?? "/", { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo completar el registro.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="max-w-lg mx-auto px-4 py-12">
      <h1 className="text-2xl font-bold text-brand-900">Creá tu cuenta</h1>
      <p className="text-gray-600 mt-1 mb-2">LibreInmuebles conecta dueños directos con interesados, sin intermediarios.</p>
      {intentWhatsapp && (
        <p className="mb-6 text-sm text-green-800 bg-green-50 border border-green-200 rounded-md px-3 py-2">
          Creá tu cuenta gratis (o <Link to="/login" state={location.state} className="underline font-medium">iniciá sesión</Link>) para escribirle por WhatsApp al dueño directo.
        </p>
      )}
      {!intentWhatsapp && <div className="mb-4" />}

      {error && (
        <div className="mb-4">
          <Alert>{error}</Alert>
        </div>
      )}

      <form onSubmit={handleSubmit} className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="first_name">
              Nombre
            </label>
            <input
              id="first_name"
              required
              maxLength={100}
              value={form.first_name}
              onChange={set("first_name")}
              className={inputCls}
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="last_name">
              Apellido
            </label>
            <input
              id="last_name"
              required
              maxLength={100}
              value={form.last_name}
              onChange={set("last_name")}
              className={inputCls}
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="email">
            Email
          </label>
          <input
            id="email"
            type="email"
            required
            value={form.email}
            onChange={set("email")}
            className={form.email && !validation.emailValid ? invalidInputCls : inputCls}
          />
          {form.email && !validation.emailValid && (
            <p className="mt-1 text-xs text-red-600">
              {validation.emailObvious
                ? "Email inválido. El dominio debe tener punto (ej. nombre@dominio.com)."
                : "Ingresá un email válido, por ejemplo nombre@dominio.com."}
            </p>
          )}
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="password">
            Contraseña (mínimo {MIN_PASSWORD} caracteres)
          </label>
          <input
            id="password"
            type="password"
            required
            minLength={MIN_PASSWORD}
            value={form.password}
            onChange={set("password")}
            className={form.password && !validation.passwordValid ? invalidInputCls : inputCls}
          />
          {form.password && !validation.passwordValid && (
            <p className="mt-1 text-xs text-red-600">La contraseña debe tener al menos {MIN_PASSWORD} caracteres.</p>
          )}
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="phone">
              {isOwner ? "Teléfono (obligatorio)" : "Teléfono (opcional)"}
            </label>
            <input
              id="phone"
              required={isOwner}
              value={form.phone}
              onChange={set("phone")}
              className={inputCls}
              placeholder="Ej.: 3772 123456"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="whatsapp">
              WhatsApp (opcional)
            </label>
            <input
              id="whatsapp"
              value={form.whatsapp}
              onChange={set("whatsapp")}
              className={inputCls}
              placeholder="Si no lo completás, usamos el teléfono"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1" htmlFor="role">
            Quiero…
          </label>
          <select id="role" value={form.role} onChange={set("role")} className={inputCls}>
            <option value="buscador">Buscar un inmueble (alquilar o comprar)</option>
            <option value="propietario">Publicar mi inmueble como dueño directo</option>
          </select>
        </div>

        <div className="space-y-3">
          {isOwner && (
            <>
              <label
                htmlFor="declaration_titular"
                className={`flex items-start gap-3 text-sm rounded-md border p-3 cursor-pointer transition ${
                  acceptedDeclaration ? "border-brand-200 bg-brand-50" : "border-gray-200 hover:border-brand-300"
                }`}
              >
                <input
                  id="declaration_titular"
                  type="checkbox"
                  checked={acceptedDeclaration}
                  onChange={(e) => setForm((f) => ({ ...f, declaration_titular: e.target.checked }))}
                  className="mt-0.5 w-4 h-4 text-brand-600"
                />
                <span>
                  Declaro bajo juramento que soy <strong>titular o poseedor directo</strong> de los inmuebles que
                  publique en la plataforma y que <strong>no</strong> soy intermediario ni agencia inmobiliaria.
                </span>
              </label>
              {!acceptedDeclaration && (
                <p className="mt-1 text-xs text-amber-700">
                  Aceptá la declaración para habilitar el botón «Crear cuenta».
                </p>
              )}

              <div className="rounded-md border border-gray-200 p-3">
                <p className="text-sm font-medium text-gray-800 mb-2">
                  ¿Poseés título de propiedad y/o autorización para ofrecer el inmueble?
                </p>
                <p className="text-xs text-gray-500 mb-2">
                  No hace falta subir ningún documento. Es una declaración: sin título o autorización no podés publicar.
                </p>
                <div className="flex gap-4">
                  <label className="flex items-center gap-2 text-sm cursor-pointer">
                    <input
                      type="radio"
                      name="titulo_autorizacion"
                      value="si"
                      checked={form.has_title_or_authorization === true}
                      onChange={() => setForm((f) => ({ ...f, has_title_or_authorization: true }))}
                      className="w-4 h-4 text-brand-600"
                    />
                    Sí
                  </label>
                  <label className="flex items-center gap-2 text-sm cursor-pointer">
                    <input
                      type="radio"
                      name="titulo_autorizacion"
                      value="no"
                      checked={form.has_title_or_authorization === false}
                      onChange={() => setForm((f) => ({ ...f, has_title_or_authorization: false }))}
                      className="w-4 h-4 text-brand-600"
                    />
                    No
                  </label>
                </div>
                {isOwner && form.has_title_or_authorization === false && (
                  <p className="mt-2 text-xs text-red-600">
                    Sin título de propiedad o autorización no podés publicar. Elegí «Buscar un inmueble» o respondé «Sí» si
                    hacés la oferta por cuenta propia del dueño.
                  </p>
                )}
              </div>
            </>
          )}
          <label
            htmlFor="accepted_terms"
            className="flex items-start gap-3 text-sm rounded-md border border-gray-200 p-3 cursor-pointer hover:border-brand-300 transition"
          >
            <input
              id="accepted_terms"
              type="checkbox"
              required
              checked={acceptedTerms}
              onChange={(e) => setAcceptedTerms(e.target.checked)}
              className="mt-0.5 w-4 h-4 text-brand-600"
            />
            <span>
              Leí y acepto los{" "}
              <a href="/terminos" target="_blank" rel="noopener noreferrer" className="text-brand-600 hover:underline">
                Términos y Condiciones
              </a>{" "}
              y la{" "}
              <a href="/privacidad" target="_blank" rel="noopener noreferrer" className="text-brand-600 hover:underline">
                Política de Privacidad
              </a>{" "}
              de LibreInmuebles.
            </span>
          </label>
          {!acceptedTerms && (
            <p className="mt-1 text-xs text-amber-700">
              Aceptá los Términos y Condiciones para habilitar el botón «Crear cuenta».
            </p>
          )}
        </div>

        <button
          type="submit"
          disabled={submitting || !canSubmit}
          className="w-full bg-brand-600 hover:bg-brand-700 disabled:opacity-40 disabled:cursor-not-allowed text-white font-medium py-2 px-4 rounded-md"
        >
          {submitting ? "Creando cuenta…" : "Crear cuenta"}
        </button>
        <p className="text-xs text-gray-400 text-center">
          Publicar es gratis y solo para dueños directos. El botón se habilita cuando completes los datos, aceptes los
          Términos y, si elegiste publicar, la declaración de titularidad.
        </p>
      </form>
    </div>
  );
}