import { useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

export function PublicOnly({ children }) {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();
  if (loading) return null;
  if (isAuthenticated) {
    return <Navigate to={location.state?.from ?? "/"} replace />;
  }
  return children;
}

export function RequireAuth({ children }) {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();
  if (loading) return null;
  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }
  return children;
}

function OwnerActivation() {
  const { becomeOwner } = useAuth();
  const [accepted, setAccepted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  async function handleActivate() {
    setSubmitting(true);
    setError(null);
    try {
      await becomeOwner(true);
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
          Tu cuenta está creada como buscador. Para publicar inmuebles (y gestionar pagos o
          destacados) necesitás declarar que sos titular o poseedor directo del inmueble.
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

        <button
          type="button"
          disabled={!accepted || submitting}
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
  const { isOwner, isStaff, loading } = useAuth();
  if (loading) return null;
  // El staff puede publicar y gestionar aunque su cuenta sea de buscador.
  if (!isOwner && !isStaff) return <OwnerActivation />;
  return children;
}

export function RequireStaff({ children }) {
  const { isStaff, loading } = useAuth();
  if (loading) return null;
  if (!isStaff) {
    return <Navigate to="/" replace />;
  }
  return children;
}