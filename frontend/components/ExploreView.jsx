"use client";

import { useState, useMemo } from "react";
import Link from "next/link";
import { useMarket } from "./MarketProvider";
import { BENCHMARKS } from "../lib/assets";
import { apiSend } from "../lib/auth";

// Sector colour palette — purely visual
const SECTOR_COLORS = {
  "Tech Giant":            { bg: "#1a2a3a", accent: "#9ebfff" },
  "Cloud & Software":      { bg: "#1a2a3a", accent: "#9ebfff" },
  "AI & Semiconductor":    { bg: "#1e2b1e", accent: "#3ddc97" },
  "Semiconductor":         { bg: "#1e2b1e", accent: "#3ddc97" },
  "Search & Cloud":        { bg: "#1a2a3a", accent: "#9ebfff" },
  "E-Commerce & Cloud":    { bg: "#1a2a3a", accent: "#9ebfff" },
  "EV & Clean Energy":     { bg: "#1b2b1a", accent: "#3ddc97" },
  "Social Tech":           { bg: "#2a1a2e", accent: "#c8a0f8" },
  "Streaming Media":       { bg: "#2a1a1a", accent: "#ff8d8d" },
  "Market Index ETF":      { bg: "#1a2228", accent: "#e7c27a" },
  "Nasdaq 100 ETF":        { bg: "#1a2228", accent: "#e7c27a" },
  "Energy & Conglomerate": { bg: "#2a2010", accent: "#e7c27a" },
  "IT & Tech Consulting":  { bg: "#1a2a3a", accent: "#9ebfff" },
  "Private Banking":       { bg: "#1a2228", accent: "#e7c27a" },
  "Enterprise IT Services":{ bg: "#1a2a3a", accent: "#9ebfff" },
  "Commercial Banking":    { bg: "#1a2228", accent: "#e7c27a" },
  "Public Sector Banking": { bg: "#1a2228", accent: "#e7c27a" },
  "Automobile & EV":       { bg: "#1b2b1a", accent: "#3ddc97" },
  "Consumer Goods / FMCG": { bg: "#2a1a1a", accent: "#ff8d8d" },
  "Telecommunications":    { bg: "#2a1a2e", accent: "#c8a0f8" },
  "Global IT Services":    { bg: "#1a2a3a", accent: "#9ebfff" },
  "NBFC & Lending":        { bg: "#1a2228", accent: "#e7c27a" },
  "Digital Currency":      { bg: "#2a1f10", accent: "#f7931a" },
};

const SECTOR_ICONS = {
  "Tech Giant":            "💻",
  "Cloud & Software":      "☁️",
  "AI & Semiconductor":    "🤖",
  "Semiconductor":         "⚡",
  "Search & Cloud":        "🔍",
  "E-Commerce & Cloud":    "🛒",
  "EV & Clean Energy":     "⚡",
  "Social Tech":           "💬",
  "Streaming Media":       "🎬",
  "Market Index ETF":      "📊",
  "Nasdaq 100 ETF":        "📈",
  "Energy & Conglomerate": "🏭",
  "IT & Tech Consulting":  "🖥️",
  "Private Banking":       "🏦",
  "Enterprise IT Services":"💼",
  "Commercial Banking":    "🏦",
  "Public Sector Banking": "🏛️",
  "Automobile & EV":       "🚗",
  "Consumer Goods / FMCG": "🛍️",
  "Telecommunications":    "📡",
  "Global IT Services":    "🌐",
  "NBFC & Lending":        "💳",
  "Digital Currency":      "₿",
};

const EXCHANGE_GROUPS = ["All", "NASDAQ", "NYSE Arca", "NSE", "Crypto"];

export function ExploreView() {
  const { ticker } = useMarket();
  const [toasts, setToasts]       = useState([]);
  const [query, setQuery]         = useState("");
  const [exchange, setExchange]   = useState("All");
  const [sortBy, setSortBy]       = useState("symbol"); // symbol | name | exchange

  function toast(msg, isError = false) {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, msg, isError }]);
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 3500);
  }

  async function add(symbol) {
    try {
      await apiSend("POST", "/api/watchlist", { ticker: symbol });
      toast(`${symbol} added to your watchlist.`);
    } catch (err) {
      toast(err.message, true);
    }
  }

  const entries = useMemo(() => {
    let list = Object.entries(BENCHMARKS);

    if (query) {
      const q = query.toLowerCase();
      list = list.filter(([sym, info]) =>
        sym.toLowerCase().includes(q) ||
        info.name.toLowerCase().includes(q) ||
        (info.exchange || "").toLowerCase().includes(q) ||
        (info.type || "").toLowerCase().includes(q)
      );
    }

    if (exchange !== "All") {
      list = list.filter(([, info]) => info.exchange === exchange);
    }

    list.sort(([aS, aI], [bS, bI]) => {
      if (sortBy === "name")     return aI.name.localeCompare(bI.name);
      if (sortBy === "exchange") return aI.exchange.localeCompare(bI.exchange);
      return aS.localeCompare(bS);
    });

    return list;
  }, [query, exchange, sortBy]);

  // Group by exchange for section headers when no filter active
  const showGrouped = !query && exchange === "All";
  const groups = useMemo(() => {
    if (!showGrouped) return null;
    const map = {};
    entries.forEach(([sym, info]) => {
      const ex = info.exchange;
      if (!map[ex]) map[ex] = [];
      map[ex].push([sym, info]);
    });
    return map;
  }, [entries, showGrouped]);

  const usStocks = entries.filter(([, i]) => i.exchange === "NASDAQ" || i.exchange === "NYSE Arca");
  const indianStocks = entries.filter(([, i]) => i.exchange === "NSE");
  const crypto = entries.filter(([, i]) => i.exchange === "Crypto");

  const statCards = [
    { label: "Total symbols", value: Object.keys(BENCHMARKS).length },
    { label: "US equities", value: usStocks.length + " stocks" },
    { label: "Indian equities", value: indianStocks.length + " stocks (NSE)" },
    { label: "Digital assets", value: crypto.length + " crypto" },
  ];

  return (
    <>
      {/* Toast notifications */}
      <div className="toast-stack" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.isError ? "toast-error" : "toast-ok"}`}>
            {t.msg}
          </div>
        ))}
      </div>

      <header className="page-head">
        <div>
          <p className="kicker">Explore</p>
          <h1 className="page-title">Calibrated Benchmarks</h1>
          <p className="page-sub">
            {Object.keys(BENCHMARKS).length} symbols across NASDAQ, NYSE, NSE, and Crypto.
            Search, filter by exchange, and open any symbol in one click. Use the top bar to predict any additional ticker worldwide.
          </p>
        </div>
      </header>

      {/* Stat summary row */}
      <div className="explore-stats">
        {statCards.map((s) => (
          <div key={s.label} className="explore-stat-card">
            <span className="explore-stat-value">{s.value}</span>
            <span className="explore-stat-label">{s.label}</span>
          </div>
        ))}
      </div>

      {/* Toolbar */}
      <div className="explore-toolbar">
        <div className="explore-search-wrap">
          <span className="explore-search-icon" aria-hidden="true">⌕</span>
          <input
            type="search"
            className="explore-search"
            placeholder="Search symbol, company, sector…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Filter stocks"
          />
        </div>
        <div className="explore-filters">
          <div className="explore-filter-group" role="group" aria-label="Filter by exchange">
            {EXCHANGE_GROUPS.map((ex) => (
              <button
                key={ex}
                type="button"
                className={`explore-filter-btn ${exchange === ex ? "is-active" : ""}`}
                onClick={() => setExchange(ex)}
              >
                {ex}
              </button>
            ))}
          </div>
          <select
            className="explore-sort"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            aria-label="Sort by"
          >
            <option value="symbol">Sort: Symbol</option>
            <option value="name">Sort: Name</option>
            <option value="exchange">Sort: Exchange</option>
          </select>
        </div>
      </div>

      {/* Results count */}
      <p className="explore-count muted">
        {entries.length === Object.keys(BENCHMARKS).length
          ? `Showing all ${entries.length} symbols`
          : `${entries.length} of ${Object.keys(BENCHMARKS).length} symbols`}
      </p>

      {entries.length === 0 && (
        <div className="explore-empty">
          <p>No symbols match your search.</p>
          <button className="btn btn-small" onClick={() => { setQuery(""); setExchange("All"); }}>
            Clear filters
          </button>
        </div>
      )}

      {/* Cards grid */}
      <div className="explore-grid">
        {entries.map(([symbol, info]) => {
          const palette = SECTOR_COLORS[info.type] || { bg: "#1a2228", accent: "#93a1b3" };
          const icon    = SECTOR_ICONS[info.type] || "📌";
          const isCurrent = symbol === ticker;
          return (
            <article
              key={symbol}
              className={`explore-card-v2 ${isCurrent ? "is-current-ticker" : ""}`}
              style={{ "--card-accent": palette.accent }}
            >
              {/* Top accent bar */}
              <div className="explore-card-accent" style={{ background: palette.accent }} />

              <div className="explore-card-inner">
                {/* Header row */}
                <div className="explore-card-header">
                  <div className="explore-card-id">
                    <span className="explore-icon">{icon}</span>
                    <strong className="explore-symbol-v2">{symbol}</strong>
                  </div>
                  <span className="explore-exchange-badge">{info.exchange}</span>
                </div>

                {/* Company name */}
                <p className="explore-company-name">{info.name}</p>

                {/* Sector tag + currency */}
                <div className="explore-meta-row">
                  <span className="explore-sector-tag" style={{ color: palette.accent }}>
                    {info.type || "Equity"}
                  </span>
                  <span className="explore-currency-tag">{info.currency}</span>
                </div>

                {isCurrent && (
                  <span className="explore-current-badge">Currently viewing</span>
                )}

                {/* Actions */}
                <div className="explore-card-actions">
                  <Link
                    className="btn btn-small explore-btn-overview"
                    href={`/desk?ticker=${encodeURIComponent(symbol)}`}
                  >
                    Overview
                  </Link>
                  <Link
                    className="btn btn-small btn-primary"
                    href={`/desk/forecast?ticker=${encodeURIComponent(symbol)}`}
                  >
                    Forecast →
                  </Link>
                  <button
                    className="btn btn-small explore-btn-watch"
                    type="button"
                    onClick={() => add(symbol)}
                    title="Add to watchlist"
                  >
                    + Watch
                  </button>
                </div>
              </div>
            </article>
          );
        })}
      </div>

      <p className="footnote">
        Current symbol on this desk: <strong>{ticker}</strong>. Use the top search bar to predict any other stock or crypto ticker the market feed recognises (NYSE, NASDAQ, NSE, Crypto).
      </p>
    </>
  );
}
