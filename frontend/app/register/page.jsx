"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AuthScreen, PasswordField, Strength } from "../../components/AuthScreen";
import { apiSend } from "../../lib/auth";

export default function RegisterPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [terms, setTerms] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiSend("POST", "/api/auth/register", {
        full_name: fullName,
        email,
        password,
        confirm_password: confirm,
        accept_terms: terms,
      });
      router.push(`/check-email?email=${encodeURIComponent(email)}`);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <AuthScreen
      title="Create an account"
      lede="The desk opens after you confirm the email. Passwords are stored as a slow hash, never as text."
      alternate={<Link href="/login">Already confirmed? Sign in</Link>}
    >
      <form className="stack-form" onSubmit={onSubmit}>
        <label className="field" htmlFor="name">
          <span>Full name</span>
          <input id="name" value={fullName} onChange={(event) => setFullName(event.target.value)} autoComplete="name" required />
        </label>
        <label className="field" htmlFor="email">
          <span>Email</span>
          <input id="email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" required />
        </label>
        <PasswordField id="password" label="Password" value={password} onChange={setPassword} autoComplete="new-password" />
        <Strength password={password} />
        <p className="muted">At least 10 characters, with upper-case, lower-case, and a number.</p>
        <PasswordField id="confirm" label="Confirm password" value={confirm} onChange={setConfirm} autoComplete="new-password" />
        <label className="check">
          <input type="checkbox" checked={terms} onChange={(event) => setTerms(event.target.checked)} />
          <span>I understand forecasts are research output, not a recommendation to trade.</span>
        </label>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="btn btn-primary" type="submit" disabled={busy}>{busy ? "Creating…" : "Create account"}</button>
      </form>
    </AuthScreen>
  );
}
