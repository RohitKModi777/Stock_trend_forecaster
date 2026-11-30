"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { apiSend, apiSession } from "../lib/auth";
import { apiGet } from "../lib/api";
import { money, signedPct } from "../lib/format";

export function WatchlistView() {
  const [items, setItems] = useState([]);
  const [quotes, setQuotes] = useState({});
  const [error, setError] = useState("");

  async function load() {
    const data = await apiSession("/api/watchlist");
    setItems(data.items || []);
    const next = {};
    await Promise.all((data.items || []).map(async (item) => {
      try {
        next[item.ticker] = await apiGet("/summary", item.ticker);
      } catch {
        next[item.ticker] = null;
      }
    }));
    setQuotes(next);
  }

  useEffect(() => {
    let active = true;
    load().catch((err) => {
      if (active) setError(err.message);
    });
    return () => {
      active = false;
    };
  }, []);

  async function remove(item) {
    await apiSend("DELETE", `/api/watchlist/${item.id}`);
    setItems((current) => current.filter((row) => row.id !== item.id));
  }

  return (
    <>
      <header className="page-head">
        <div>
          <p className="kicker">Watchlist</p>
          <h1 className="page-title">Names saved to this account</h1>
          <p className="page-sub">The list is stored for the signed-in user. Another account cannot read or delete it.</p>
        </div>
      </header>
      {error && <p className="form-error">{error}</p>}
      {!items.length && !error && <p className="muted">No symbols yet. Add one from Explore.</p>}
      <div className="stack">
        {items.map((item) => {
          const quote = quotes[item.ticker];
          return (
            <article className="card watch-row" key={item.id}>
              <div>
                <strong>{item.ticker}</strong>
                <p className="muted">{quote ? quote.company_name : "Quote loading"}</p>
              </div>
              <div>
                {quote && (
                  <>
                    <strong>{money(quote.currency, quote.current_close)}</strong>
                    <p className={quote.is_positive ? "delta delta-up" : "delta delta-down"}>{signedPct(quote.change_percent)}</p>
                  </>
                )}
              </div>
              <div className="hero-actions">
                <Link className="btn btn-small" href={`/desk?ticker=${encodeURIComponent(item.ticker)}`}>Open</Link>
                <button className="btn btn-small" type="button" onClick={() => remove(item)}>Remove</button>
              </div>
            </article>
          );
        })}
      </div>
    </>
  );
}
