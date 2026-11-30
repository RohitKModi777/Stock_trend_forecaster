"use client";

import { useState } from "react";
import Link from "next/link";
import { Mark } from "./Mark";
import { passwordScore } from "../lib/auth";

export function AuthScreen({ title, lede, children, alternate }) {
  return (
    <div className="auth-split">
      <section className="auth-brand">
        <Mark />
        <p className="kicker">StockTrend</p>
        <h1>A desk for the next close, with the account attached to the work.</h1>
        <ul>
          <li>Email confirmation and password reset stay on the server.</li>
          <li>Each watchlist belongs to one signed-in account.</li>
          <li>Forecasts you open are stored. Reconstructed samples are labeled as such.</li>
        </ul>
      </section>
      <section className="auth-panel">
        <h2 className="serif">{title}</h2>
        {lede && <p className="muted">{lede}</p>}
        {children}
        {alternate && <div className="auth-alt">{alternate}</div>}
      </section>
    </div>
  );
}

export function PasswordField({ id, label, value, onChange, autoComplete }) {
  const [visible, setVisible] = useState(false);
  return (
    <label className="field" htmlFor={id}>
      <span>{label}</span>
      <span className="field-row">
        <input
          id={id}
          type={visible ? "text" : "password"}
          value={value}
          autoComplete={autoComplete}
          onChange={(event) => onChange(event.target.value)}
          required
        />
        <button type="button" className="btn btn-small" onClick={() => setVisible((open) => !open)}>
          {visible ? "Hide" : "Show"}
        </button>
      </span>
    </label>
  );
}

export function Strength({ password }) {
  const score = passwordScore(password);
  return (
    <div className="strength" aria-hidden="true">
      {Array.from({ length: 4 }, (_, index) => (
        <span key={index} className={index < score ? "is-on" : undefined} />
      ))}
    </div>
  );
}

export function AuthLinks({ children }) {
  return <p className="auth-alt">{children}</p>;
}

export function TextLink({ href, children }) {
  return <Link className="link-arrow" href={href}>{children}</Link>;
}
