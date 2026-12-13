import { createContext, useCallback, useEffect, useMemo, useState } from "react";
import axios from "axios";
import { AUTH_API_BASE } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const refresh = useCallback(async () => {
    try {
      let response;
      try { response = await axios.get(`${AUTH_API_BASE}/api/auth/verify-token`, { withCredentials: true }); }
      catch {
        await axios.post(`${AUTH_API_BASE}/api/auth/refresh`, {}, { withCredentials: true });
        response = await axios.get(`${AUTH_API_BASE}/api/auth/verify-token`, { withCredentials: true });
      }
      setUser(response.data.user || null);
    } catch {
      setUser(null);
    } finally { setLoading(false); }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(refresh, 0);
    window.addEventListener("vireza-auth-change", refresh);
    return () => { window.clearTimeout(timer); window.removeEventListener("vireza-auth-change", refresh); };
  }, [refresh]);

  const logout = useCallback(async () => {
    try {
      await axios.post(`${AUTH_API_BASE}/api/auth/logout`, {}, { withCredentials: true });
      setUser(null);
      return true;
    } catch { return false; }
  }, []);

  const value = useMemo(() => ({ user, loading, refresh, logout }), [user, loading, refresh, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export { AuthContext };
