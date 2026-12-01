"use client";

import { createContext, useContext, useEffect, useRef, useState } from "react";
import { apiGet } from "../lib/api";

const MarketContext = createContext(null);

// Auto-refresh interval — 60 s during market hours feels live without hammering the API
const AUTO_REFRESH_MS = 60_000;

export function MarketProvider({ ticker, initialDays = 1, children }) {
  const [summary, setSummary]   = useState(null);
  const [history, setHistory]   = useState(null);
  const [predict, setPredict]   = useState(null);
  const [days, setDays]         = useState(initialDays);
  const [errors, setErrors]     = useState({});
  const [pending, setPending]   = useState({ summary: true, history: true, predict: true });
  const [loadedAt, setLoadedAt] = useState(null);
  const [nonce, setNonce]       = useState(0);
  const [activeTicker, setActiveTicker] = useState(ticker);
  const [activeInitDays, setActiveInitDays] = useState(initialDays);
  // Track whether we are live-ticking so the UI can show an indicator
  const [autoRefreshing, setAutoRefreshing] = useState(false);
  const autoRefreshRef = useRef(null);

  // Reset all state when ticker changes
  if (activeTicker !== ticker) {
    setActiveTicker(ticker);
    setSummary(null);
    setHistory(null);
    setPredict(null);
    setDays(initialDays);
    setActiveInitDays(initialDays);
    setErrors({});
    setLoadedAt(null);
    setPending({ summary: true, history: true, predict: true });
  } else if (activeInitDays !== initialDays) {
    setActiveInitDays(initialDays);
    setDays(initialDays);
  }

  // Main data fetch
  useEffect(() => {
    let active = true;
    setPending({ summary: true, history: true, predict: true });
    setErrors({});

    function run(key, path, apply, params = {}) {
      apiGet(path, ticker, params)
        .then((data)  => { if (active) apply(data); })
        .catch((err)  => { if (active) setErrors((prev) => ({ ...prev, [key]: err.message })); })
        .finally(()   => { if (active) setPending((prev) => ({ ...prev, [key]: false })); });
    }

    run("summary", "/summary", (data) => { setSummary(data); setLoadedAt(new Date()); });
    run("history", "/history", setHistory);
    run("predict", "/predict", setPredict, { days });

    return () => { active = false; };
  }, [ticker, nonce, days]);

  // Auto-refresh: re-fetch summary every 60 s so charts stay live
  useEffect(() => {
    // Clear any existing interval when ticker or days changes
    if (autoRefreshRef.current) clearInterval(autoRefreshRef.current);

    autoRefreshRef.current = setInterval(() => {
      setAutoRefreshing(true);
      let done = 0;
      const finish = () => { done++; if (done === 3) setAutoRefreshing(false); };

      let active = true;
      apiGet("/summary", ticker)
        .then((d)  => { if (active) { setSummary(d); setLoadedAt(new Date()); } })
        .catch(()  => {})
        .finally(() => { finish(); });

      apiGet("/history", ticker)
        .then((d)  => { if (active) setHistory(d); })
        .catch(()  => {})
        .finally(() => { finish(); });

      apiGet("/predict", ticker, { days })
        .then((d)  => { if (active) setPredict(d); })
        .catch(()  => {})
        .finally(() => { finish(); });

      return () => { active = false; };
    }, AUTO_REFRESH_MS);

    return () => {
      if (autoRefreshRef.current) clearInterval(autoRefreshRef.current);
    };
  }, [ticker, days]);

  const settled = !pending.summary && !pending.history && !pending.predict;
  const offline = settled && !summary && !history && !predict &&
    Boolean(errors.summary || errors.history || errors.predict);

  const value = {
    ticker,
    summary,
    history,
    predict,
    days,
    setDays,
    errors,
    pending,
    loadedAt,
    offline,
    autoRefreshing,
    reload: () => setNonce((v) => v + 1),
  };

  return <MarketContext.Provider value={value}>{children}</MarketContext.Provider>;
}

export function useMarket() {
  const ctx = useContext(MarketContext);
  if (!ctx) throw new Error("useMarket must be used inside MarketProvider");
  return ctx;
}
