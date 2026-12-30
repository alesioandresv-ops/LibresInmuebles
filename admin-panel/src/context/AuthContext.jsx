import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { apiFetch, ApiError, setToken, getToken } from "../api/client.js";
import { login as apiLogin } from "../api/admin.js";

const Ctx = createContext(null);

export function AuthProvider({ children }) {
  const [token, setTok] = useState(getToken());
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(getToken()));
  const [sessionError, setSessionError] = useState(null);
  const attemptRef = useRef(0);

  const logout = useCallback(() => {
    ++attemptRef.current;
    setToken(null);
    setTok(null);
    setUser(null);
    setSessionError(null);
    setLoading(false);
  }, []);

  const refreshSession = useCallback(async () => {
    const currentAttempt = ++attemptRef.current;
    const currentToken = getToken();
    if (!currentToken) {
      setTok(null);
      setUser(null);
      setSessionError(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setSessionError(null);
    try {
      const me = await apiFetch("/auth/me");
      if (currentAttempt !== attemptRef.current) return;
      if (!me?.is_staff) {
        logout();
        return;
      }
      setUser(me);
      setTok(currentToken);
      setSessionError(null);
    } catch (err) {
      if (currentAttempt !== attemptRef.current) return;
      if (err instanceof ApiError && err.status === 401) {
        logout();
        return;
      }
      setSessionError(
        err?.message ||
          "No pudimos verificar la sesión porque el servidor tardó en responder. Reintentá en unos segundos."
      );
    } finally {
      if (currentAttempt === attemptRef.current) {
        setLoading(false);
      }
    }
  }, [logout]);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  useEffect(() => {
    const h = () => logout();
    window.addEventListener("admin:unauthorized", h);
    return () => window.removeEventListener("admin:unauthorized", h);
  }, [logout]);

  const signIn = async (email, password) => {
    ++attemptRef.current;
    const res = await apiLogin(email, password);
    setToken(res.access_token);
    setTok(res.access_token);
    setUser(res.user);
    setSessionError(null);
    setLoading(false);
    return res.user;
  };

  return (
    <Ctx.Provider
      value={{
        token,
        user,
        loading,
        sessionError,
        retrySession: refreshSession,
        signIn,
        logout,
        isAuthed: !!token,
      }}
    >
      {children}
    </Ctx.Provider>
  );
}

export function useAuth() {
  return useContext(Ctx);
}
