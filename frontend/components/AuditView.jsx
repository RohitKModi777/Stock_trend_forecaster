"use client";

import { useEffect, useState } from "react";
import { useMarket } from "./MarketProvider";
import { PriceChart } from "./Charts";
import { apiSession } from "../lib/auth";

export function AuditView() {
  const { ticker, summary, history, pending, errors } = useMarket();
  const rows = history?.history || [];
  const series = history?.raw_history || [];
  const name = summary?.company_name || ticker;
  const correct = rows.filter((row) => row.direction === "CORRECT").length;
  const inside = rows.filter((row) => row.inBand === "YES").length;
  const [stored, setStored] = useState([]);

  useEffect(() => {
    let active = true;
    apiSession(`/api/forecasts?ticker=${encodeURIComponent(ticker)}`)
      .then((data) => {
        if (active) setStored(data.items || []);
      })
      .catch(() => {
        if (active) setStored([]);
      });
    return () => {
      active = false;
    };
  }, [ticker]);

  return (
    <>
      <header className="page-head">
        <div>
          <p className="kicker">Audit trail · {ticker}</p>
          <h1 className="page-title">What the last reads got right</h1>
          <p className="page-sub">
            Stored forecasts are the reads this account actually opened. The table under them is a reconstructed illustration for {name}, not an accuracy score.
          </p>
        </div>
      </header>

      {!history && pending.history && <div className="skeleton sk-chart" aria-hidden="true" />}

      {!history && errors.history && !pending.history && (
        <div className="banner banner-inline" role="alert">{errors.history}</div>
      )}

      <article className="card stack-top">
        <div className="card-head">
          <h2>Stored forecasts</h2>
          <span className="muted">{stored.length ? `${stored.length} saved` : "None yet"}</span>
        </div>
        {!stored.length && <p className="muted">Open Predictions for this symbol. The blend is saved here, then marked settled after that session's close exists.</p>}
        {stored.length > 0 && (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr><th>Target</th><th>Ensemble</th><th>Actual</th><th>Residual</th><th>Status</th></tr>
              </thead>
              <tbody>
                {stored.map((row) => (
                  <tr key={row.id}>
                    <td>{row.target_session}</td>
                    <td>{row.ensemble}</td>
                    <td>{row.actual_close ?? "—"}</td>
                    <td>{row.residual ?? "—"}</td>
                    <td>{row.status}{row.direction_correct === true ? " · direction matched" : row.direction_correct === false ? " · direction diverged" : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </article>

      {history && (
        <>
          <p className="footnote">{history.history_note}</p>
          <section className="stats-row" aria-label="Audit summary">
            <article className="kpi">
              <span className="kpi-label">Sessions reviewed</span>
              <strong className="kpi-value">{rows.length}</strong>
            </article>
            <article className="kpi">
              <span className="kpi-label">Direction matched</span>
              <strong className="kpi-value">{rows.length ? `${correct} of ${rows.length}` : "—"}</strong>
            </article>
            <article className="kpi">
              <span className="kpi-label">Inside the band</span>
              <strong className="kpi-value">{rows.length ? `${inside} of ${rows.length}` : "—"}</strong>
            </article>
          </section>

          <article className="card">
            <div className="table-wrap">
              <table className="data">
                <caption className="sr">Forecast against actual for recent sessions</caption>
                <thead>
                  <tr>
                    <th scope="col">Session</th>
                    <th scope="col">Forecast</th>
                    <th scope="col">Actual</th>
                    <th scope="col">Residual</th>
                    <th scope="col">Direction</th>
                    <th scope="col">In band</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.length === 0 && (
                    <tr>
                      <td colSpan={6}>No audit rows were returned.</td>
                    </tr>
                  )}
                  {rows.map((row, index) => (
                    <tr key={`${row.date}-${index}`}>
                      <td>{row.date}</td>
                      <td>{row.forecast}</td>
                      <td>{row.actual}</td>
                      <td>{row.residual}</td>
                      <td>
                        <span className={row.direction === "CORRECT" ? "badge badge-ok" : "badge badge-no"}>
                          {row.direction}
                        </span>
                      </td>
                      <td>
                        <span className={row.inBand === "YES" ? "badge badge-ok" : "badge badge-no"}>
                          {row.inBand}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </article>

          <article className="card stack-top">
            <div className="card-head">
              <h2>Settled closes behind the audit</h2>
              <span className="muted">Thirty sessions from the history feed</span>
            </div>
            <PriceChart series={series} currency={history.currency || summary?.currency || "$"} />
          </article>
        </>
      )}
    </>
  );
}
