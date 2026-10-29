import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const NAV = [
  { to: "/", label: "Dashboard" },
  { to: "/users", label: "Usuarios" },
  { to: "/properties", label: "Publicaciones" },
  { to: "/payments", label: "Pagos" },
  { to: "/reports", label: "Reportes" },
];

export default function Layout({ children }) {
  const { pathname } = useLocation();
  const { logout, user } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <div className="min-h-screen flex bg-gray-100">
      <aside className="w-60 bg-slate-900 text-white flex flex-col">
        <div className="p-4 text-lg font-bold border-b border-white/10">Admin Panel</div>
        <nav className="flex-1 p-2 space-y-1">
          {NAV.map((n) => (
            <Link
              key={n.to}
              to={n.to}
              className={`block px-3 py-2 rounded-md text-sm ${
                pathname === n.to ? "bg-white/20" : "hover:bg-white/10"
              }`}
            >
              {n.label}
            </Link>
          ))}
        </nav>
        <div className="p-4 border-t border-white/10 text-xs">
          <div className="mb-2 opacity-80">{user?.email}</div>
          <button
            onClick={handleLogout}
            className="w-full px-3 py-2 rounded-md bg-white/10 hover:bg-white/20 text-sm"
          >
            Salir
          </button>
        </div>
      </aside>
      <main className="flex-1 p-6 overflow-auto">{children}</main>
    </div>
  );
}