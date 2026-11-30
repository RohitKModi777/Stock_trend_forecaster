"use client";

import { useMarket } from "./MarketProvider";
import { CandlestickChart, CorridorChart } from "./Charts";
import { MODEL_BLEND } from "../lib/assets";
import { money, signedMoney, signedPct, toneForDirection, toneForNumber } from "../lib/format";

export function ForecastView() {
  const { ticker, summary, history, predict, days, setDays, pending, errors } = useMarket();
  const currency = predict?.currency || summary?.currency || "$";
  const name = summary?.company_name || predict?.full_name || ticker;
  const ensemble = Number(predict?.target_forecast ?? predict?.predictions?.ensemble);
  const current = Number(predict?.current_close ?? summary?.current_close);
  const tone = toneForDirection(predict?.direction);
  const isMulti = (days || 1) > 1;

  return (
    <>
      <header className="page-head">
        <div>
          <p className="kicker">Forecast · {ticker}</p>
          <h1 className="page-title">
            {isMulti
              ? `${days}-day forward projection for ${name} (${ticker})`
              : `Next session for ${name} (${ticker})`}
          </h1>
          <p className="page-sub">
            {isMulti
              ? `Target session ${predict?.target_display_date || predict?.target_session}. The model simulates multi-day walk-forward price paths with expanding uncertainty bounds.`
              : "The published close is a weighted blend. Direction, the confidence reading, and both corridors follow that blend."}
          </p>
        </div>
        <div className="horizon-picker">
          <span className="horizon-label">Forecast Horizon:</span>
          {[
            [1, "Next Day (1D)"],
            [3, "3 Days"],
            [5, "5 Days (1W)"],
            [7, "7 Days"],
            [14, "14 Days (2W)"],
            [30, "30 Days (1M)"],
          ].map(([d, label]) => (
            <button
              key={d}
              type="button"
              className={days === d ? "horizon-btn is-active" : "horizon-btn"}
              onClick={() => setDays(d)}
            >
              {label}
            </button>
          ))}
        </div>
      </header>

      {!predict && pending.predict && (
        <article className="card">
          <div className="skeleton sk-block" aria-hidden="true" />
          <p className="muted">Evaluating TimesFM 3.0, LSTM neural network, and ARIMA models…</p>
        </article>
      )}

      {!predict && errors.predict && !pending.predict && (
        <div className="banner banner-inline" role="alert">{errors.predict}</div>
      )}

      {predict && (
        <>
          <article className="card ensemble">
            {/* LEFT — price + sparkline mini-chart */}
            <div className="ensemble-left">
              <p className="kicker">Ensemble close</p>
              <p className="callout-price">{money(currency, ensemble)}</p>
              <p className={`delta delta-${toneForNumber(predict.predicted_change)}`}>
                {signedMoney(currency, predict.predicted_change)} ({signedPct(predict.predicted_change_percent)}) from {money(currency, current)}
              </p>

              {/* Mini sparkline built inline from history */}
              {history?.raw_history?.length > 1 && (
                <MiniSparkline
                  series={history.raw_history}
                  rising={predict.predicted_change >= 0}
                />
              )}

              {/* Quick KPI strip */}
              <div className="ensemble-kpis">
                {summary?.day_low != null && summary?.day_high != null && (
                  <div className="ensemble-kpi">
                    <span className="ensemble-kpi-label">Day range</span>
                    <span className="ensemble-kpi-val">
                      {money(currency, summary.day_low)} – {money(currency, summary.day_high)}
                    </span>
                  </div>
                )}
                {summary?.week_52_low != null && summary?.week_52_high != null && (
                  <div className="ensemble-kpi">
                    <span className="ensemble-kpi-label">52-week</span>
                    <span className="ensemble-kpi-val">
                      {money(currency, summary.week_52_low)} – {money(currency, summary.week_52_high)}
                    </span>
                  </div>
                )}
                {summary?.volume != null && (
                  <div className="ensemble-kpi">
                    <span className="ensemble-kpi-label">Volume</span>
                    <span className="ensemble-kpi-val">
                      {Number(summary.volume).toLocaleString()}
                    </span>
                  </div>
                )}
                <div className="ensemble-kpi">
                  <span className="ensemble-kpi-label">Target session</span>
                  <span className="ensemble-kpi-val">
                    {predict.target_display_date || predict.target_session}
                  </span>
                </div>
              </div>
            </div>

            {/* RIGHT — direction pill + confidence + model note */}
            <div className="ensemble-side">
              <span className={`pill pill-${tone}`}>{predict.direction}</span>
              <p className="confidence">
                <span className="muted">Confidence reading</span>
                <strong>{Number(predict.confidence_score).toFixed(1)}</strong>
              </p>

              {/* Visual confidence bar */}
              <div className="confidence-bar-wrap">
                <div
                  className="confidence-bar-fill"
                  style={{ width: `${Math.min(100, Number(predict.confidence_score))}%` }}
                />
              </div>

              <p className="muted">
                TimesFM 3.0 (40%), LSTM (35%), ARIMA (25%) model blend.
                Primary sequence output {money(currency, predict.primary_forecast)}.
              </p>
              <p className="muted">{predict.confidence_note}</p>

              {/* Volatility sigma chip */}
              <div className="ensemble-sigma">
                <span className="ensemble-sigma-label">Daily σ</span>
                <span className="ensemble-sigma-val">{money(currency, predict.volatility_sigma)}</span>
              </div>
            </div>
          </article>

          <section className="model-grid" aria-label="Model prints">
            {MODEL_BLEND.map((model) => {
              const value = Number(predict.predictions?.[model.key]);
              const gap = value - current;
              return (
                <article key={model.key} className="model-card">
                  <header className="card-head">
                    <h2>{model.label}</h2>
                    <span className="muted">{model.weight}%</span>
                  </header>
                  <strong>{money(currency, value)}</strong>
                  <p className={`delta delta-${toneForNumber(gap)}`}>{signedMoney(currency, gap)}</p>
                  <p className="muted model-detail">{model.detail}</p>
                </article>
              );
            })}
          </section>

          <article className="card stack-top">
            <div className="card-head">
              <h2>Where the models sit</h2>
              <span className="muted">Same scale, last close included</span>
            </div>
            <Spread
              currency={currency}
              current={current}
              rows={[
                ["Last close", current, false],
                ["TimesFM 3.0", predict.predictions?.timesfm, false],
                ["LSTM", predict.predictions?.lstm, false],
                ["ARIMA", predict.predictions?.arima, false],
                ["Ensemble", predict.predictions?.ensemble, true],
              ]}
            />
          </article>

          <article className="card stack-top">
            <div className="card-head">
              <h2>OHLC Candlestick — last 60 sessions</h2>
              <span className="muted">Open · High · Low · Close</span>
            </div>
            <CandlestickChart
              series={history?.raw_history || []}
              currency={currency}
            />
          </article>

          <article className="card stack-top">
            <div className="card-head">
              <h2>{isMulti ? `${days}-Day Uncertainty corridor fan` : "Uncertainty corridor"}</h2>
              <span className="muted">Sigma move {money(currency, predict.volatility_sigma)}</span>
            </div>
            <CorridorChart
              series={history?.raw_history || []}
              currency={currency}
              forecast={ensemble}
              low1={predict.corridor_1sigma?.low}
              high1={predict.corridor_1sigma?.high}
              low2={predict.corridor_2sigma?.low}
              high2={predict.corridor_2sigma?.high}
              multiDay={predict.multi_day_forecast || []}
            />
            <div className="band-notes">
              <p><span>1σ corridor</span> {money(currency, predict.corridor_1sigma?.low)} – {money(currency, predict.corridor_1sigma?.high)}</p>
              <p><span>2σ corridor</span> {money(currency, predict.corridor_2sigma?.low)} – {money(currency, predict.corridor_2sigma?.high)}</p>
            </div>
          </article>

          {predict.multi_day_forecast?.length > 1 && (
            <article className="card stack-top">
              <div className="card-head">
                <h2>Day-by-day future closing trajectory</h2>
                <span className="muted">{days} forward sessions projected</span>
              </div>
              <div className="table-wrap">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Session</th>
                      <th>Target Date</th>
                      <th>Projected Close</th>
                      <th>Expected Change</th>
                      <th>1σ Corridor (68%)</th>
                      <th>2σ Corridor (95%)</th>
                      <th>Directional Bias</th>
                    </tr>
                  </thead>
                  <tbody>
                    {predict.multi_day_forecast.map((step) => (
                      <tr key={step.day}>
                        <td><strong>Day {step.day}</strong></td>
                        <td>{step.display_date} ({step.date})</td>
                        <td><strong>{money(currency, step.predicted_close)}</strong></td>
                        <td className={`delta delta-${toneForNumber(step.predicted_change)}`}>
                          {signedMoney(currency, step.predicted_change)} ({signedPct(step.predicted_change_percent)})
                        </td>
                        <td>{money(currency, step.corridor_1sigma.low)} – {money(currency, step.corridor_1sigma.high)}</td>
                        <td>{money(currency, step.corridor_2sigma.low)} – {money(currency, step.corridor_2sigma.high)}</td>
                        <td><span className={`badge ${step.predicted_change >= 0 ? "badge-ok" : ""}`}>{step.direction}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </article>
          )}

          <section className="stack-top">
            <div className="section-head tight">
              <h2>Factor notes</h2>
              <p className="page-sub">{predict.market_drivers_note || "The engine attaches these readings to the direction of the blend."}</p>
            </div>
            <div className="driver-grid">
              {(predict.market_drivers || []).map((driver) => (
                <article key={driver.name} className="card driver">
                  <header className="card-head">
                    <h3>{driver.name}</h3>
                    <strong>{driver.score}</strong>
                  </header>
                  <div className="meter" aria-hidden="true">
                    <span style={{ width: `${Math.max(0, Math.min(100, Number(driver.score) || 0))}%` }} />
                  </div>
                  <p>{driver.bias}</p>
                  <p className="muted">{driver.details}</p>
                </article>
              ))}
            </div>
          </section>

          <article className="card stack-top">
            <div className="card-head">
              <h2>Recent validation log</h2>
              <span className="muted">Forecast against the settled close</span>
            </div>
            <ol className="log">
              {(predict.history_logs || []).map((row, index) => (
                <li key={`${row.date}-${index}`}>
                  <span>{row.date}</span>
                  <span>Actual {money(currency, row.actual)}</span>
                  <span>Forecast {money(currency, row.predicted)}</span>
                  <span>{row.error}</span>
                  <span className={String(row.status).includes("HIT") ? "badge badge-ok" : "badge"}>
                    {row.status}
                  </span>
                </li>
              ))}
            </ol>
          </article>

          <p className="footnote">
            Ensemble architecture: Google TimesFM 3.0 foundation model (40%), LSTM neural network (35%), and ARIMA (25%).
          </p>
        </>
      )}
    </>
  );
}

function MiniSparkline({ series, rising }) {
  const closes = series.slice(-30).map((p) => Number(p.close)).filter(Number.isFinite);
  if (closes.length < 2) return null;
  const W = 260, H = 52, pad = 2;
  const min = Math.min(...closes);
  const max = Math.max(...closes);
  const span = max - min || 1;
  const pts = closes.map((v, i) => {
    const x = pad + (i / (closes.length - 1)) * (W - pad * 2);
    const y = pad + (1 - (v - min) / span) * (H - pad * 2);
    return `${x},${y}`;
  });
  const color = rising ? "#00b386" : "#eb5757";
  const polyline = pts.join(" ");
  const last = pts[pts.length - 1].split(",");
  return (
    <div className="mini-spark-wrap" aria-hidden="true">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} preserveAspectRatio="none">
        <polyline
          points={polyline}
          fill="none"
          stroke={color}
          strokeWidth="1.8"
          strokeLinejoin="round"
          strokeLinecap="round"
          opacity="0.9"
        />
        <circle cx={last[0]} cy={last[1]} r="3" fill={color} />
      </svg>
      <div className="mini-spark-labels">
        <span style={{ color }}>{rising ? "▲" : "▼"} 30-day trend</span>
        <span className="muted">{series.slice(-30)[0]?.date} → {series[series.length - 1]?.date}</span>
      </div>
    </div>
  );
}

function Spread({ currency, current, rows }) {  const numbers = rows.map((row) => Number(row[1])).filter(Number.isFinite);
  if (!numbers.length) return null;
  const min = Math.min(...numbers, Number(current));
  const max = Math.max(...numbers, Number(current));
  const span = max - min || 1;
  const pad = span * 0.12;
  const lo = min - pad;
  const hi = max + pad;
  const pos = (value) => ((Number(value) - lo) / (hi - lo)) * 100;

  return (
    <div className="spread">
      {rows.map(([label, value, featured]) => (
        <div className="spread-row" key={label}>
          <span>{label}</span>
          <div className="spread-track">
            <i className={featured ? "is-ensemble" : undefined} style={{ left: `${pos(value)}%` }} />
          </div>
          <b>{money(currency, value)}</b>
        </div>
      ))}
    </div>
  );
}
