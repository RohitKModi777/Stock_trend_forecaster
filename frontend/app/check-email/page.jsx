"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AuthScreen } from "../../components/AuthScreen";
import { apiSend } from "../../lib/auth";

function CheckEmail() {
  const initial = useSearchParams().get("email") || "";
  const [email, setEmail] = useState(initial);
  const [message, setMessage] = useState("Open the confirmation link in your email. It expires in 24 hours.");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function resend(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await apiSend("POST", "/api/auth/resend-verification", { email });
      setMessage(data.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthScreen title="Check your email" alternate={<Link href="/login">Back to sign in</Link>}>
      <form className="stack-form" onSubmit={resend}>
        <p className="notice" role="status">{message}</p>
        <p className="muted">When mail is not configured, the message is saved under backend/var/outbox so a local setup can still be confirmed.</p>
        <label className="field" htmlFor="email">
          <span>Email</span>
          <input id="email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
        </label>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? "Sending…" : "Resend confirmation"}</button>
      </form>
    </AuthScreen>
  );
}

export default function CheckEmailPage() {
  return (
    <Suspense fallback={<div className="boot"><p>Loading…</p></div>}>
      <CheckEmail />
    </Suspense>
  );
}
