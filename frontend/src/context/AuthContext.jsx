import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";

const AuthCtx = createContext(null);

export const OFFICE = ["institution_admin", "principal", "admission_staff", "campus_admin"];

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);

  const checkAuth = useCallback(async () => {
    try {
      const { data } = await api.get("/auth/me");
      setUser(data);
    } catch {
      setUser(false);
    }
  }, []);

  useEffect(() => {
    // Skip /me while returning from Google; AuthCallback exchanges the session first.
    if (window.location.hash?.includes("session_id=")) {
      return;
    }
    checkAuth();
  }, [checkAuth]);

  const logout = async () => {
    await api.post("/auth/logout").catch(() => {});
    setUser(false);
  };

  const has = (...roles) => !!user && (user.roles || []).some((r) => roles.includes(r));
  return <AuthCtx.Provider value={{ user, setUser, logout, checkAuth, has }}>{children}</AuthCtx.Provider>;
}

export const useAuth = () => useContext(AuthCtx);

export function homePath(u) {
  if (u?.platform_role && !(u.roles || []).length) return "/app/platform";
  return "/app";
}
