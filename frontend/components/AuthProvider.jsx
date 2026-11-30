"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { apiSession, apiSend } from "../lib/auth";

const AuthContext = createContext(null);

export function applyTheme(theme) {
  const next = theme === "light" ? "light" : "dark";
  if (typeof document !== "undefined") {
    document.documentElement.dataset.theme = next;
  }
  try {
    localStorage.setItem("st-theme", next);
  } catch {
    /* theme stays on the document for this tab */
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    apiSession("/api/auth/me")
      .then((data) => {
        if (!active) return;
        setUser(data.user);
        if (data.user?.preferences?.theme) applyTheme(data.user.preferences.theme);
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const value = useMemo(() => ({
    user,
    loading,
    setUser,
    applyTheme,
    async logout() {
      await apiSend("POST", "/api/auth/logout");
      setUser(null);
    },
  }), [user, loading]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
