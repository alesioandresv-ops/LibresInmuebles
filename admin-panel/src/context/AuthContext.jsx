import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { setToken, getToken } from "../api/client.js";
import { login as apiLogin } from "../api/admin.js";

const Ctx = createContext(null);

export function AuthProvider({ children }) {
  const [token, setTok] = useState(getToken());
  const [user, setUser] = useState(null);

  const logout = useCallback(() => {
    setToken(null);
    setTok(null);
    setUser(null);
  }, []);

  useEffect(() => {
    const h = () => logout();
    window.addEventListener("admin:unauthorized", h);
    return () => window.removeEventListener("admin:unauthorized", h);
  }, [logout]);

  const signIn = async (email, password) => {
    const res = await apiLogin(email, password);
    setToken(res.access_token);
    setTok(res.access_token);
    setUser(res.user);
    return res.user;
  };

  return (
    <Ctx.Provider value={{ token, user, signIn, logout, isAuthed: !!token }}>
      {children}
    </Ctx.Provider>
  );
}

export function useAuth() {
  return useContext(Ctx);
}