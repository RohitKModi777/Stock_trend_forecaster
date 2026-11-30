"use client";

import { useState } from "react";
import { useAuth } from "./AuthProvider";
import { PasswordField } from "./AuthScreen";
import { apiSend } from "../lib/auth";

export function SettingsView() {
  const { user, setUser, applyTheme, logout } = useAuth();
  const [name, setName] = useState(user.full_name);
  const [email, setEmail] = useState("");
  const [emailPassword, setEmailPassword] = useState("");
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [ticker, setTicker] = useState(user.preferences.default_ticker);
  const [currency, setCurrency] = useState(user.preferences.preferred_currency);
  const [notify, setNotify] = useState(user.preferences.notify_product);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [currentTheme, setCurrentTheme] = useState(
    typeof document !== "undefined" ? document.documentElement.dataset.theme || "dark" : "dark"
  );

  function toggleTheme() {
    const next = currentTheme === "light" ? "dark" : "light";
    applyTheme(next);
    setCurrentTheme(next);
  }

  async function run(action) {
    setError("");
    setMessage("");
    try {
      const data = await action();
      if (data?.user) setUser(data.user);
      setMessage(data?.message || "Saved.");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <>
      <header className="page-head">
        <div>
          <p className="kicker">Settings</p>
          <h1 className="page-title">{user.full_name}</h1>
          <p className="page-sub">{user.email} · {user.role} · {user.is_verified ? "Email confirmed" : "Email unconfirmed"} · joined {user.created_at?.slice(0, 10)}</p>
        </div>
      </header>
      {message && <p className="notice">{message}</p>}
      {error && <p className="form-error">{error}</p>}
      <div className="settings-grid">
        <form className="card stack-form" onSubmit={(event) => { event.preventDefault(); run(() => apiSend("PATCH", "/api/account", { full_name: name })); }}>
          <h2>Profile</h2>
          <label className="field"><span>Full name</span><input value={name} onChange={(event) => setName(event.target.value)} /></label>
          <button className="btn btn-primary btn-small" type="submit">Save name</button>
        </form>
        <form className="card stack-form" onSubmit={(event) => {
          event.preventDefault();
          run(async () => {
            const data = await apiSend("PUT", "/api/account/preferences", {
              theme: document.documentElement.dataset.theme || "dark",
              default_ticker: ticker,
              preferred_currency: currency,
              notify_product: notify,
            });
            return data;
          });
        }}>
          <h2>Desk preferences</h2>
          <label className="field"><span>Default symbol</span><input value={ticker} onChange={(event) => setTicker(event.target.value.toUpperCase())} /></label>
          <label className="field">
            <span>Preferred currency label</span>
            <select value={currency} onChange={(event) => setCurrency(event.target.value)}>
              <option value="USD">USD</option>
              <option value="INR">INR</option>
            </select>
          </label>
          <p className="muted">Quotes stay in the listing currency. This label does not convert prices.</p>
          <label className="check"><input type="checkbox" checked={notify} onChange={(event) => setNotify(event.target.checked)} /><span>Product email, including the welcome note</span></label>
          <p className="muted">Password-change messages are always sent.</p>
          <div className="hero-actions">
            <button className="btn btn-small theme-toggle-btn" type="button" onClick={toggleTheme}>
              {currentTheme === "light" ? "🌙 Switch to Night (Dark)" : "☀️ Switch to Day (Light)"}
            </button>
            <button className="btn btn-primary btn-small" type="submit">Save preferences</button>
          </div>
        </form>
        <form className="card stack-form" onSubmit={(event) => { event.preventDefault(); run(() => apiSend("POST", "/api/account/email", { email, password: emailPassword })); }}>
          <h2>Change email</h2>
          <label className="field"><span>New email</span><input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
          <PasswordField id="email-password" label="Current password" value={emailPassword} onChange={setEmailPassword} autoComplete="current-password" />
          <button className="btn btn-small" type="submit">Send confirmation</button>
        </form>
        <form className="card stack-form" onSubmit={(event) => {
          event.preventDefault();
          run(() => apiSend("POST", "/api/auth/change-password", {
            current_password: current,
            password,
            confirm_password: confirm,
          }));
        }}>
          <h2>Change password</h2>
          <PasswordField id="current" label="Current password" value={current} onChange={setCurrent} autoComplete="current-password" />
          <PasswordField id="next" label="New password" value={password} onChange={setPassword} autoComplete="new-password" />
          <PasswordField id="confirm" label="Confirm password" value={confirm} onChange={setConfirm} autoComplete="new-password" />
          <button className="btn btn-small" type="submit">Update password</button>
        </form>
      </div>
      <button className="btn stack-top" type="button" onClick={() => logout().then(() => { window.location.href = "/login"; })}>Log out</button>
    </>
  );
}
