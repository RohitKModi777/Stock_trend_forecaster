"use client";

import { useMarket } from "./MarketProvider";
import { PriceChart } from "./Charts";
import { money, signedPct } from "../lib/format";

export function MarketView() {
  const { ticker, summary, history, pending } = useMarket();
  const series = history?.raw_history || [];
  const currency = history?.currency || summary?.currency || "$";
  const closes = series.map((point) => Number(point.close));
  const sma5 = movingAverage(closes, 5);
  const returns = closes.map((value, index) => (index === 0 || !closes[index - 1] ? null : (value - closes[index - 1]) / closes[index - 1]));
  const recent = returns.filter((value) => value !== null).slice(-10);
  const variance = recent.length
    ? recent.reduce((sum, value) => sum + (value - average(recent)) ** 2, 0) / recent.length
    : 0;
  const volatility = Math.sqrt(variance) * Math.sqrt(252) * 100;

  return (
    <>
      <header className="page-head">
        <div>
          <p className="kicker">Market · <span className="ticker-badge">{ticker}</span></p>
          <h1 className="page-title">{summary?.company_name ? `${summary.company_name} (${ticker})` : `${ticker} Market History`}</h1>
          <p className="page-sub">
            Figures come from the daily history feed{history?.data_source ? ` (${history.data_source})` : ""}. Moving averages and volatility are calculated here from those closes.
          </p>
        </div>
      </header>
      {!series.length && pending.history && <div className="skeleton sk-chart" />}
      {series.length > 0 && (
        <>
          <section className="kpi-grid">
            <article className="kpi"><span className="kpi-label">Sessions in view</span><strong className="kpi-value">{series.length}</strong></article>
            <article className="kpi"><span className="kpi-label">Latest close</span><strong className="kpi-value">{money(currency, closes[closes.length - 1])}</strong></article>
            <article className="kpi"><span className="kpi-label">5-session average</span><strong className="kpi-value">{money(currency, sma5[sma5.length - 1])}</strong></article>
            <article className="kpi"><span className="kpi-label">10-session realized vol</span><strong className="kpi-value">{recent.length ? `${volatility.toFixed(1)}%` : "—"}</strong></article>
          </section>
          <article className="card stack-top">
            <div className="card-head"><h2>Closes</h2><span className="muted">Annualized vol uses the last 10 daily returns</span></div>
            <PriceChart series={series} currency={currency} />
          </article>
          <article className="card stack-top">
            <div className="table-wrap">
              <table className="data">
                <caption className="sr">Recent open, high, low, close, and volume</caption>
                <thead>
                  <tr>
                    <th>Session</th><th>Open</th><th>High</th><th>Low</th><th>Close</th><th>Return</th><th>Volume</th>
                  </tr>
                </thead>
                <tbody>
                  {series.slice(-12).reverse().map((point, index) => {
                    const position = series.length - index - 1;
                    const change = returns[position];
                    return (
                      <tr key={`${point.iso || point.date}-${index}`}>
                        <td>{point.iso || point.date}</td>
                        <td>{money(currency, point.open)}</td>
                        <td>{money(currency, point.high)}</td>
                        <td>{money(currency, point.low)}</td>
                        <td>{money(currency, point.close)}</td>
                        <td>{change === null ? "—" : signedPct(change * 100)}</td>
                        <td>{Number(point.volume).toLocaleString("en-US")}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </article>
        </>
      )}
    </>
  );
}

function movingAverage(values, window) {
  return values.map((_, index) => {
    if (index < window - 1) return null;
    return average(values.slice(index - window + 1, index + 1));
  });
}

function average(values) {
  if (!values.length) return null;
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}
