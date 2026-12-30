import { useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

export function SessionConnectionError() {
  const { sessionError, retrySession, logout } = useAuth();
  return (
    <div className="max-w-lg mx-auto px-4 py-16">
      <div className="bg-white rounded-xl border border-amber-200 shadow-sm p-6 text-center">
        <h2 className="text-lg font-bold text-brand-900">No pudimos verificar tu sesión</h2>
        <p className="mt-2 text-sm text-gray-600">
          {sessionError ||
            "El servidor está tardando en responder (puede estar iniciándose tras unos minutos sin uso)."}
        </p>
        <p className="mt-2 text-xs text-gray-500">
          Tu sesión sigue guardada: no hace falta volver a registrarte. Reintentá en unos segundos.
        </p>
        <div className="mt-5 flex items-center justify-center gap-3">
          <button
            type="button"
            onClick={() => retrySession?.()}
            className="rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
          >
            Reintentar
          </button>
          <button
            type="button"
            onClick={() => logout?.()}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:border-brand-500"
          >
            Cerrar sesión
          </button>
        </div>
      </div>
    </div>
  );
}

export function PublicOnly({ children }) {
  const { isAuthenticated, loading, sessionError } = useAuth();
  const location = useLocation();
  if (loading) return null;
  if (isAuthenticated) {
    return <Navigate to={location.state?.from ?? "/"} replace />;
  }
  if (sessionError) return <SessionConnectionError />;
  return children;
}

export function RequireAuth({ children }) {
  const { isAuthenticated, loading, sessionError } = useAuth();
  const location = useLocation();
  if (loading) return null;
  if (!isAuthenticated && sessionError) return <SessionConnectionError />;
  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }
  return children;
}

function OwnerActivation() {
  const { becomeOwner } = useAuth();
  const [accepted, setAccepted] = useState(false);
  const [hasTitle, setHasTitle] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  async function handleActivate() {
    setSubmitting(true);
    setError(null);
    try {
      await becomeOwner(true, hasTitle);
    } catch (e) {
      setError(e.message ?? "No se pudo activar el perfil de Dueño Directo.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="max-w-lg mx-auto px-4 py-12">
      <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-6">
        <h1 className="text-2xl font-bold text-brand-900">Activá tu perfil de Dueño Directo</h1>
        <p className="text-gray-600 mt-2 text-sm">
          Tu cuenta está creada como buscador. Para publicar inmuebles (y gestionar destacados)
          necesitás declarar que sos titular o poseedor directo y que poseés el título de propiedad
          o una autorización para ofrecerlo. Publicar es gratis; el destacado es opcional y de pago.
        </p>

        {error && (
          <p className="mt-4 text-sm text-red-700 bg-red-50 border border-red-200 rounded-md p-3">{error}</p>
        )}

        <label className="mt-5 flex items-start gap-3 text-sm rounded-md border border-gray-200 p-3 cursor-pointer hover:border-brand-300">
          <input
            type="checkbox"
            checked={accepted}
            onChange={(e) => setAccepted(e.target.checked)}
            className="mt-0.5 w-4 h-4 text-brand-600"
          />
          <span>
            Declaro bajo juramento que soy <strong>titular o poseedor directo</strong> de los
            inmuebles que publique y que <strong>no</strong> soy intermediario ni agencia inmobiliaria.
          </span>
        </label>

        <div className="mt-4 rounded-md border border-gray-200 p-3">
          <p className="text-sm font-medium text-gray-800 mb-2">
            ¿Poseés título de propiedad y/o autorización para ofrecer el inmueble?
          </p>
          <p className="text-xs text-gray-500 mb-2">No hace falta subir documentos: es una declaración.</p>
          <div className="flex gap-4">
            <label className="flex items-center gap-2 text-sm cursor-pointer">
              <input
                type="radio"
                name="activacion_titulo"
                checked={hasTitle === true}
                onChange={() => setHasTitle(true)}
                className="w-4 h-4 text-brand-600"
              />
              Sí
            </label>
            <label className="flex items-center gap-2 text-sm cursor-pointer">
              <input
                type="radio"
                name="activacion_titulo"
                checked={hasTitle === false}
                onChange={() => setHasTitle(false)}
                className="w-4 h-4 text-brand-600"
              />
              No
            </label>
          </div>
          {!hasTitle && (
            <p className="mt-2 text-xs text-red-600">
              Sin título de propiedad o autorización no podés publicar en LibreInmuebles.
            </p>
          )}
        </div>

        <button
          type="button"
          disabled={!accepted || !hasTitle || submitting}
          onClick={handleActivate}
          className="mt-5 w-full rounded-md bg-brand-600 px-4 py-2 text-white text-sm font-medium hover:bg-brand-700 disabled:opacity-40 disabled:cursor-not-allowed"
        >
          {submitting ? "Activando…" : "Activar perfil de dueño"}
        </button>
      </div>
    </div>
  );
}

export function RequireOwner({ children }) {
  const { isAuthenticated, isOwner, isStaff, loading, sessionError } = useAuth();
  if (loading) return null;
  if (!isAuthenticated && sessionError) return <SessionConnectionError />;
  // El staff puede publicar y gestionar aunque su cuenta sea de buscador.
  if (!isOwner && !isStaff) return <OwnerActivation />;
  return children;
}

export function RequireStaff({ children }) {
  const { isAuthenticated, isStaff, loading, sessionError } = useAuth();
  if (loading) return null;
  if (!isAuthenticated && sessionError) return <SessionConnectionError />;
  if (!isStaff) {
    return <Navigate to="/" replace />;
  }
  return children;
}