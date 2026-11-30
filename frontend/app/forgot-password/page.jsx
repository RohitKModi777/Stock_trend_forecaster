"use client";

import { useState } from "react";
import Link from "next/link";
import { AuthScreen } from "../../components/AuthScreen";
import { apiSend } from "../../lib/auth";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await apiSend("POST", "/api/auth/forgot-password", { email });
      setMessage(data.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthScreen title="Forgot password" lede="If the email matches an account, a one-time link arrives. The link expires in 30 minutes." alternate={<Link href="/login">Back to sign in</Link>}>
      <form className="stack-form" onSubmit={onSubmit}>
        <label className="field" htmlFor="email">
          <span>Email</span>
          <input id="email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
        </label>
        {message && <p className="notice" role="status">{message}</p>}
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? "Sending…" : "Send reset link"}</button>
      </form>
    </AuthScreen>
  );
}
