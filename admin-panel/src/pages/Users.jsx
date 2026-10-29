import { useCallback, useEffect, useState } from "react";
import { deleteUser, listUsers, resetPassword, updateUser } from "../api/admin.js";

export default function Users() {
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [isStaff, setIsStaff] = useState("");
  const [isActive, setIsActive] = useState("");
  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [resetting, setResetting] = useState(null);
  const [newPass, setNewPass] = useState("");

  const load = useCallback(
    async (page = 1) => {
      setLoading(true);
      setError(null);
      try {
        const res = await listUsers({
          search: q,
          page,
          limit: 20,
          is_staff: isStaff,
          is_active: isActive,
        });
        setData(res);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    },
    [q, isStaff, isActive]
  );

  useEffect(() => {
    load(1);
  }, [load]);

  async function toggleActive(u) {
    setError(null);
    try {
      const updated = await updateUser(u.id, { is_active: !u.is_active });
      setData((d) => ({ ...d, items: d.items.map((x) => (x.id === updated.id ? updated : x)) }));
    } catch (e) {
      setError(e.message);
    }
  }

  async function toggleStaff(u) {
    setError(null);
    try {
      const updated = await updateUser(u.id, { is_staff: !u.is_staff });
      setData((d) => ({ ...d, items: d.items.map((x) => (x.id === updated.id ? updated : x)) }));
    } catch (e) {
      setError(e.message);
    }
  }

  async function handleDelete(u) {
    if (!window.confirm(`¿Borrar usuario ${u.email}?`)) return;
    setError(null);
    try {
      await deleteUser(u.id);
      await load(data.page);
    } catch (e) {
      setError(e.message);
    }
  }

  async function confirmReset() {
    if (!resetting) return;
    setError(null);
    try {
      await resetPassword(resetting.id, newPass);
      setResetting(null);
      setNewPass("");
      alert("Contraseña restablecida.");
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold text-slate-900">Usuarios</h1>
      {error && <div className="text-sm text-red-600 bg-red-50 border border-red-200 rounded p-2">{error}</div>}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          setQ(search.trim());
        }}
        className="flex gap-2 flex-wrap"
      >
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Buscar por email o nombre…"
          className="flex-1 min-w-[200px] border border-gray-300 rounded-md px-3 py-2 text-sm"
        />
        <select value={isStaff} onChange={(e) => setIsStaff(e.target.value)} className="border border-gray-300 rounded-md px-3 py-2 text-sm">
          <option value="">Staff: todos</option>
          <option value="true">Solo staff</option>
          <option value="false">No staff</option>
        </select>
        <select value={isActive} onChange={(e) => setIsActive(e.target.value)} className="border border-gray-300 rounded-md px-3 py-2 text-sm">
          <option value="">Activo: todos</option>
          <option value="true">Activos</option>
          <option value="false">Baneados</option>
        </select>
        <button type="submit" className="px-4 py-2 rounded-md border border-gray-300 text-sm hover:border-blue-500">
          Buscar
        </button>
      </form>

      {loading ? (
        <div>Cargando…</div>
      ) : data.items.length === 0 ? (
        <div className="text-center py-16 text-gray-500 bg-white rounded-xl border border-gray-200">Sin usuarios.</div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-left">
              <tr>
                <th className="p-3">Email</th>
                <th className="p-3">Nombre</th>
                <th className="p-3">Staff</th>
                <th className="p-3">Activo</th>
                <th className="p-3">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((u) => (
                <tr key={u.id} className="border-t border-gray-100">
                  <td className="p-3">{u.email}</td>
                  <td className="p-3">{u.first_name} {u.last_name}</td>
                  <td className="p-3">
                    <span className={`text-xs px-2 py-0.5 rounded-full border ${u.is_staff ? "bg-blue-50 text-blue-700 border-blue-200" : "bg-gray-50 text-gray-600 border-gray-200"}`}>
                      {u.is_staff ? "Staff" : "—"}
                    </span>
                  </td>
                  <td className="p-3">
                    <span className={`text-xs px-2 py-0.5 rounded-full border ${u.is_active ? "bg-emerald-50 text-emerald-700 border-emerald-200" : "bg-red-50 text-red-700 border-red-200"}`}>
                      {u.is_active ? "Activo" : "Baneado"}
                    </span>
                  </td>
                  <td className="p-3 flex flex-wrap gap-2">
                    <button onClick={() => { setResetting(u); setNewPass(""); }} className="px-2 py-1 rounded border border-gray-300 text-xs hover:border-blue-500">
                      Reset pass
                    </button>
                    <button onClick={() => toggleActive(u)} className="px-2 py-1 rounded border border-gray-300 text-xs hover:border-blue-500">
                      {u.is_active ? "Banear" : "Activar"}
                    </button>
                    <button onClick={() => toggleStaff(u)} className="px-2 py-1 rounded border border-gray-300 text-xs hover:border-blue-500">
                      {u.is_staff ? "Quitar staff" : "Hacer staff"}
                    </button>
                    <button onClick={() => handleDelete(u)} className="px-2 py-1 rounded bg-red-600 text-white text-xs hover:bg-red-700">
                      Borrar
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {data.total_pages > 1 && (
        <div className="flex items-center justify-center gap-4">
          <button disabled={data.page <= 1} onClick={() => load(data.page - 1)} className="px-4 py-2 rounded-md border border-gray-300 text-sm disabled:opacity-40">
            ← Anterior
          </button>
          <span className="text-sm text-gray-600">Página {data.page} de {data.total_pages}</span>
          <button disabled={data.page >= data.total_pages} onClick={() => load(data.page + 1)} className="px-4 py-2 rounded-md border border-gray-300 text-sm disabled:opacity-40">
            Siguiente →
          </button>
        </div>
      )}

      {resetting && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl p-6 max-w-md w-full">
            <h3 className="text-lg font-bold text-slate-900 mb-2">Resetear contraseña</h3>
            <p className="text-sm text-gray-600 mb-3">{resetting.email}</p>
            <input
              type="password"
              value={newPass}
              onChange={(e) => setNewPass(e.target.value)}
              placeholder="Nueva contraseña"
              className="w-full border border-gray-300 rounded-md px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2 mt-4">
              <button onClick={() => setResetting(null)} className="px-4 py-2 rounded-md border border-gray-300 text-sm">
                Cancelar
              </button>
              <button onClick={confirmReset} className="px-4 py-2 rounded-md bg-blue-600 text-white text-sm font-medium">
                Guardar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}