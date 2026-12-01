"use client";

import Link from "next/link";
import { useMarket } from "./MarketProvider";
import { PriceChart } from "./Charts";
import { clock, money, rangePct, signedMoney, signedPct, toneForDirection, volume } from "../lib/format";

export function OverviewView() {
  const { ticker, summary, history, predict, pending, loadedAt } = useMarket();
  const currency = summary?.currency || predict?.currency || "$";
  const series = history?.raw_history || [];
  const tone = toneForDirection(predict?.direction);

  return (
    <>
      <header className="page-head">
        <div>
          <p className="kicker">Overview · <span className="ticker-badge">{ticker}</span></p>
          <h1 className="page-title">
            {summary?.company_name || ticker} <span className="ticker-badge ticker-badge-large">{ticker}</span>
          </h1>
          <p className="page-sub">
            {summary ? `${summary.exchange} · Symbol: ${summary.ticker}` : ticker}
            {loadedAt ? ` · read at ${clock(loadedAt)}` : ""}
          </p>
        </div>
        {summary && (
          <div className="price-block">
            <strong>{money(currency, summary.current_close)}</strong>
            <p className={summary.is_positive ? "delta delta-up" : "delta delta-down"}>
              {signedMoney(currency, summary.change)} ({signedPct(summary.change_percent)})
            </p>
          </div>
        )}
      </header>

      {!summary && pending.summary && (
        <div className="kpi-grid" aria-hidden="true">
          {Array.from({ length: 4 }, (_, index) => <div key={index} className="skeleton sk-block" />)}
        </div>
      )}

      {summary && (
        <>
          <section className="kpi-grid" aria-label="Session figures">
            <Kpi label="Previous close" value={money(currency, summary.previous_close)} />
            <Kpi label="Open" value={money(currency, summary.day_open)} />
            <Kpi label="Volume" value={volume(summary.volume)} />
            <Kpi
              label="Typical one-day move"
              value={predict ? money(currency, predict.volatility_sigma) : pending.predict ? "Fitting…" : "—"}
            />
          </section>

          <section className="layout-2 range-grid">
            <RangeCard
              label="Today's range"
              low={summary.day_low}
              high={summary.day_high}
              value={summary.current_close}
              currency={currency}
            />
            <RangeCard
              label="52-week range"
              low={summary["52_week_low"]}
              high={summary["52_week_high"]}
              value={summary.current_close}
              currency={currency}
            />
          </section>
        </>
      )}

      <section className="layout-2 stack-top">
        <article className="card">
          <div className="card-head">
            <h2>Recent closes</h2>
            <span className="muted">{series.length ? `${series.length} sessions` : "History"}</span>
          </div>
          {series.length ? (
            <PriceChart series={series} currency={currency} />
          ) : pending.history ? (
            <div className="skeleton sk-chart" aria-hidden="true" />
          ) : (
            <p className="muted">Price history is unavailable for this symbol.</p>
          )}
        </article>

        <article className="card callout">
          <p className="kicker">Next session &amp; Future horizons</p>
          {predict ? (
            <>
              <p className="callout-label">Ensemble close ({predict.target_display_date || "Next session"})</p>
              <p className="callout-price">{money(predict.currency, predict.predictions?.ensemble)}</p>
              <p className={`delta delta-${toneForNumberClass(predict.predicted_change)}`}>
                {signedMoney(predict.currency, predict.predicted_change)} ({signedPct(predict.predicted_change_percent)})
              </p>
              <span className={`pill pill-${tone}`}>{predict.direction}</span>
              <dl className="callout-list">
                <div>
                  <dt>Confidence reading</dt>
                  <dd>{Number(predict.confidence_score).toFixed(1)}</dd>
                </div>
                <div>
                  <dt>1σ corridor</dt>
                  <dd>
                    {money(predict.currency, predict.corridor_1sigma?.low)} – {money(predict.currency, predict.corridor_1sigma?.high)}
                  </dd>
                </div>
              </dl>
              <div className="callout-future-pills">
                <span className="muted" style={{ fontSize: "12px", display: "block", marginBottom: "6px" }}>Multi-day forecast:</span>
                <div className="pills-row">
                  {[
                    [1, "1D"],
                    [3, "3D"],
                    [5, "5D"],
                    [7, "7D"],
                    [14, "14D"],
                    [30, "30D"],
                  ].map(([d, lbl]) => (
                    <Link
                      key={d}
                      className="horizon-mini-pill"
                      href={`/desk/forecast?ticker=${encodeURIComponent(ticker)}&days=${d}`}
                    >
                      {lbl}
                    </Link>
                  ))}
                </div>
              </div>
              <Link className="link-arrow" href={`/desk/forecast?ticker=${encodeURIComponent(ticker)}`}>
                Open full multi-day forecast →
              </Link>
            </>
          ) : pending.predict ? (
            <>
              <div className="skeleton sk-block" aria-hidden="true" />
              <p className="muted">Evaluating TimesFM 3.0, LSTM, and ARIMA on the trailing year. The first read can take a moment.</p>
            </>
          ) : (
            <p className="muted">The blend did not return a forecast for this symbol.</p>
          )}
        </article>
      </section>
    </>
  );
}

function toneForNumberClass(value) {
  const amount = Number(value);
  if (!Number.isFinite(amount) || amount === 0) return "flat";
  return amount > 0 ? "up" : "down";
}

function Kpi({ label, value }) {
  return (
    <article className="kpi">
      <span className="kpi-label">{label}</span>
      <strong className="kpi-value">{value}</strong>
    </article>
  );
}

function RangeCard({ label, low, high, value, currency }) {
  const pct = rangePct(value, low, high);
  return (
    <article className="card">
      <div className="card-head">
        <h2>{label}</h2>
        <span className="muted">{money(currency, value)}</span>
      </div>
      <div
        className="range"
        role="img"
        aria-label={`${label}: ${money(currency, value)} between ${money(currency, low)} and ${money(currency, high)}`}
      >
        <span className="range-track">
          <span className="range-dot" style={{ left: `${pct}%` }} />
        </span>
      </div>
      <div className="range-labels">
        <span>{money(currency, low)}</span>
        <span>{money(currency, high)}</span>
      </div>
    </article>
  );
}
