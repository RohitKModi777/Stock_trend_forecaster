"use client";

import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AuthScreen, PasswordField } from "../../components/AuthScreen";
import { apiSend } from "../../lib/auth";
import { useAuth } from "../../components/AuthProvider";
import Link from "next/link";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const { setUser, applyTheme } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const next = safeNext(params.get("next"));

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await apiSend("POST", "/api/auth/login", { email, password, remember });
      setUser(data.user);
      if (data.user?.preferences?.theme) applyTheme(data.user.preferences.theme);
      router.push(next);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthScreen
      title="Sign in"
      lede="Use the email you confirmed. Unconfirmed accounts stay on the check-email page."
      alternate={
        <>
          <Link href="/forgot-password">Forgot password</Link>
          <Link href="/register">Create an account</Link>
        </>
      }
    >
      <form className="stack-form" onSubmit={onSubmit}>
        <label className="field" htmlFor="email">
          <span>Email</span>
          <input id="email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
        </label>
        <PasswordField id="password" label="Password" value={password} onChange={setPassword} autoComplete="current-password" />
        <label className="check">
          <input type="checkbox" checked={remember} onChange={(event) => setRemember(event.target.checked)} />
          <span>Remember this browser for 14 days</span>
        </label>
        {error && <p className="form-error" role="alert">{error}</p>}
        {error.includes("Confirm your email") && (
          <Link className="link-arrow" href={`/check-email?email=${encodeURIComponent(email)}`}>Resend the confirmation link</Link>
        )}
        <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </AuthScreen>
  );
}

function safeNext(value) {
  if (!value || !value.startsWith("/") || value.startsWith("//")) return "/desk";
  return value;
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="boot"><p>Opening sign in…</p></div>}>
      <LoginForm />
    </Suspense>
  );
}
