"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AuthScreen, PasswordField, Strength } from "../../components/AuthScreen";
import { apiSend } from "../../lib/auth";

function ResetForm() {
  const params = useSearchParams();
  const token = params.get("token") || "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await apiSend("POST", "/api/auth/reset-password", {
        token,
        password,
        confirm_password: confirm,
      });
      setMessage(data.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthScreen title="Choose a new password" lede="This link works once. Signing in elsewhere will need the new password." alternate={<Link href="/login">Go to sign in</Link>}>
      <form className="stack-form" onSubmit={onSubmit}>
        <PasswordField id="password" label="New password" value={password} onChange={setPassword} autoComplete="new-password" />
        <Strength password={password} />
        <PasswordField id="confirm" label="Confirm password" value={confirm} onChange={setConfirm} autoComplete="new-password" />
        {message && <p className="notice" role="status">{message}</p>}
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="btn btn-primary" type="submit" disabled={busy || !token}>{busy ? "Updating…" : "Update password"}</button>
      </form>
    </AuthScreen>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<div className="boot"><p>Opening reset…</p></div>}>
      <ResetForm />
    </Suspense>
  );
}
