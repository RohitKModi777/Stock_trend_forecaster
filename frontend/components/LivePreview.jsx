"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { apiGet } from "../lib/api";
import { money, signedMoney, signedPct, toneForDirection } from "../lib/format";

export function LivePreview() {
  const [summary, setSummary] = useState(null);
  const [predict, setPredict] = useState(null);
  const [offline, setOffline] = useState(false);
  const [predicting, setPredicting] = useState(true);

  useEffect(() => {
    let active = true;
    apiGet("/summary", "AAPL")
      .then((data) => {
        if (active) setSummary(data);
      })
      .catch(() => {
        if (active) setOffline(true);
      });
    apiGet("/predict", "AAPL")
      .then((data) => {
        if (active) setPredict(data);
      })
      .catch(() => {
        if (active) setOffline(true);
      })
      .finally(() => {
        if (active) setPredicting(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const currency = summary?.currency || predict?.currency || "$";
  const ensemble = predict?.predictions?.ensemble;
  const tone = toneForDirection(predict?.direction);

  return (
    <article className="ticket">
      <div className="ticket-top">
        <div>
          <p className="kicker">Live desk · AAPL</p>
          <h2 className="serif ticket-name">{summary?.company_name || "Apple Inc."}</h2>
        </div>
        <span className="pill">{summary?.exchange || "NASDAQ"}</span>
      </div>

      {summary ? (
        <>
          <p className="ticket-price">{money(currency, summary.current_close)}</p>
          <p className={summary.is_positive ? "delta delta-up" : "delta delta-down"}>
            {signedMoney(currency, summary.change)} ({signedPct(summary.change_percent)}) on the session
          </p>
        </>
      ) : offline ? (
        <p className="muted ticket-wait">
          Start the API and this card fills with the live Apple quote and the next-session blend.
        </p>
      ) : (
        <div className="skeleton sk-block" aria-hidden="true" />
      )}

      {Number.isFinite(Number(ensemble)) && (
        <div className="ticket-forecast">
          <span className="muted">Ensemble next close</span>
          <strong>{money(predict.currency, ensemble)}</strong>
          <span className={`pill pill-${tone}`}>{predict.direction}</span>
          <span className="muted">
            {signedMoney(predict.currency, predict.predicted_change)} ({signedPct(predict.predicted_change_percent)}) versus the last close
          </span>
        </div>
      )}

      {predicting && summary && !ensemble && (
        <p className="muted ticket-wait">Evaluating TimesFM 3.0, LSTM, and ARIMA on the trailing year…</p>
      )}

      <Link className="link-arrow" href="/desk?ticker=AAPL">Open Apple on the desk</Link>
    </article>
  );
}
