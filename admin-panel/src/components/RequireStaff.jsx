import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

export default function RequireStaff({ children }) {
  const { isAuthed, loading, user, sessionError, retrySession, logout } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-100 text-sm text-gray-600">
        Verificando sesión…
      </div>
    );
  }
  if (!isAuthed) return <Navigate to="/login" replace />;

  if (sessionError || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-100 p-4">
        <div className="bg-white p-8 rounded-xl shadow-md w-full max-w-md space-y-4 text-center">
          <h1 className="text-xl font-bold text-slate-900">No pudimos verificar tu sesión</h1>
          <p className="text-sm text-gray-600">
            {sessionError ||
              "El servidor tardó en responder. Tu token sigue guardado; reintentá en unos segundos."}
          </p>
          <div className="flex justify-center gap-3">
            <button
              type="button"
              onClick={() => retrySession()}
              className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-md text-sm font-medium"
            >
              Reintentar
            </button>
            <button
              type="button"
              onClick={logout}
              className="border border-gray-300 hover:bg-gray-50 text-gray-700 px-4 py-2 rounded-md text-sm"
            >
              Cerrar sesión
            </button>
          </div>
        </div>
      </div>
    );
  }

  return children;
}
