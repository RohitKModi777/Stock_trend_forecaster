"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AuthScreen } from "../../components/AuthScreen";
import { apiSend } from "../../lib/auth";

function VerifyForm() {
  const token = useSearchParams().get("token") || "";
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) {
      setError("This confirmation link is missing.");
      return;
    }
    let active = true;
    apiSend("POST", "/api/auth/verify-email", { token })
      .then((data) => {
        if (active) setMessage(data.message);
      })
      .catch((err) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [token]);

  return (
    <AuthScreen title="Email confirmation" alternate={<Link href="/login">Continue to sign in</Link>}>
      {!message && !error && <p className="muted">Checking the link…</p>}
      {message && <p className="notice" role="status">{message}</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
    </AuthScreen>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<div className="boot"><p>Checking the link…</p></div>}>
      <VerifyForm />
    </Suspense>
  );
}
