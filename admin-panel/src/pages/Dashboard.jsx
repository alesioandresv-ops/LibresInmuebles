import { useEffect, useState } from "react";
import { getStats } from "../api/admin.js";

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    getStats()
      .then(setStats)
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="text-red-600">{error}</div>;
  if (!stats) return <div>Cargando…</div>;

  const cards = [
    { label: "Usuarios", value: stats.total_users },
    { label: "Publicaciones", value: stats.total_properties },
    { label: "Pendientes", value: stats.pending_properties },
    { label: "Destacadas", value: stats.featured_count },
    { label: "Pagos pendientes", value: stats.pending_payments },
  ];

  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-900 mb-6">Dashboard</h1>
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        {cards.map((c) => (
          <div key={c.label} className="bg-white rounded-xl border border-gray-200 p-4">
            <span className="block text-2xl font-extrabold text-slate-900">{c.value}</span>
            <span className="block text-xs text-gray-500 mt-1">{c.label}</span>
          </div>
        ))}
      </div>
    </div>
  );
}