"use client";

import { useEffect, useState } from "react";
import { useAuth } from "./AuthProvider";

export function ThemeToggle({ className = "", showLabel = true }) {
  const { applyTheme } = useAuth();
  const [theme, setTheme] = useState("dark");

  useEffect(() => {
    if (typeof document !== "undefined") {
      setTheme(document.documentElement.dataset.theme || "dark");
    }
  }, []);

  function toggle() {
    const next = theme === "light" ? "dark" : "light";
    applyTheme(next);
    setTheme(next);
  }

  return (
    <button
      className={`btn btn-small theme-toggle-btn ${className}`}
      type="button"
      onClick={toggle}
      title={theme === "light" ? "Switch to Night mode (Dark)" : "Switch to Day mode (Light)"}
      aria-label="Toggle Day / Night theme"
    >
      <span className="theme-icon" aria-hidden="true">{theme === "light" ? "🌙" : "☀️"}</span>
      {showLabel && <span className="theme-text">{theme === "light" ? "Night" : "Day"}</span>}
    </button>
  );
}
