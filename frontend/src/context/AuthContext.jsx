import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import {
  becomeOwner as apiBecomeOwner,
  fetchMe,
  login as apiLogin,
  register as apiRegister,
} from "../api/auth.js";
import { ApiError, getToken, setToken } from "../api/client.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState(null);
  const attemptRef = useRef(0);

  const retrySession = useCallback(async () => {
    const currentAttempt = ++attemptRef.current;
    if (!getToken()) {
      setSessionError(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setSessionError(null);
    try {
      const me = await fetchMe();
      if (currentAttempt !== attemptRef.current) return;
      setUser(me);
      setSessionError(null);
    } catch (err) {
      if (currentAttempt !== attemptRef.current) return;
      if (err instanceof ApiError && err.status === 401) {
        // Token inválido o expirado de verdad: se cierra la sesión.
        setToken(null);
        setUser(null);
        setSessionError(null);
      } else {
        // Cold start de Render, timeout o error transitorio 5xx: NO borramos el token
        // ni mandamos al login; ofrecemos reintentar conservando la sesión guardada.
        setUser(null);
        setSessionError(
          err?.message ||
            "No pudimos verificar tu sesión porque el servidor tardó en responder. Reintentá en unos segundos."
        );
      }
    } finally {
      if (currentAttempt === attemptRef.current) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    function onUnauthorized() {
      ++attemptRef.current;
      setUser(null);
      setSessionError(null);
      setLoading(false);
    }
    window.addEventListener("auth:unauthorized", onUnauthorized);
    return () => window.removeEventListener("auth:unauthorized", onUnauthorized);
  }, []);

  useEffect(() => {
    retrySession();
  }, [retrySession]);

  const login = useCallback(async (email, password) => {
    ++attemptRef.current;
    const res = await apiLogin(email, password);
    setToken(res.access_token);
    setSessionError(null);
    setUser(res.user);
    setLoading(false);
    return res.user;
  }, []);

  const register = useCallback(async (payload) => {
    ++attemptRef.current;
    const res = await apiRegister(payload);
    setToken(res.access_token);
    setSessionError(null);
    setUser(res.user);
    setLoading(false);
    return res.user;
  }, []);

  const logout = useCallback(() => {
    ++attemptRef.current;
    setToken(null);
    setSessionError(null);
    setUser(null);
    setLoading(false);
  }, []);

  const becomeOwner = useCallback(async (declarationTitular = false, hasTitleOrAuthorization = false) => {
    const updated = await apiBecomeOwner(declarationTitular, hasTitleOrAuthorization);
    setUser(updated);
    return updated;
  }, []);

  const value = useMemo(
    () => ({
      user,
      loading,
      sessionError,
      retrySession,
      isAuthenticated: Boolean(user),
      isOwner: user?.role === "propietario",
      isStaff: user?.is_staff === true,
      login,
      register,
      logout,
      becomeOwner,
    }),
    [user, loading, sessionError, retrySession, login, register, logout, becomeOwner]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth debe usarse dentro de <AuthProvider>.");
  return ctx;
}
