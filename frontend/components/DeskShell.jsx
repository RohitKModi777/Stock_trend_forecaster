"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Mark } from "./Mark";
import { MarketProvider, useMarket } from "./MarketProvider";
import { useAuth } from "./AuthProvider";
import { apiGet } from "../lib/api";
import { BENCHMARKS, DISCLAIMER, benchmarkName } from "../lib/assets";
import { money, signedPct } from "../lib/format";

const LINKS = [
  ["/desk",           "📊", "Overview"],
  ["/desk/explore",   "🔍", "Explore"],
  ["/desk/forecast",  "🎯", "Predictions"],
  ["/desk/models",    "🤖", "Models"],
  ["/desk/market",    "📈", "Market"],
  ["/desk/audit",     "📋", "Forecast History"],
  ["/desk/watchlist", "⭐", "Watchlist"],
  ["/desk/settings",  "⚙️", "Settings"],
];

const SIDEBAR_MIN     = 60;
const SIDEBAR_MAX     = 480;
const SIDEBAR_DEFAULT = 272;

export function DeskShell({ children }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  useEffect(() => {
    if (!loading && !user) {
      const next = `${pathname}${searchParams.toString() ? `?${searchParams.toString()}` : ""}`;
      router.replace(`/login?next=${encodeURIComponent(next)}`);
    }
  }, [loading, user, pathname, router, searchParams]);

  if (loading || !user) {
    return <div className="boot"><p>Checking your session…</p></div>;
  }

  const ticker = (searchParams.get("ticker") || user.preferences?.default_ticker || "AAPL").trim().toUpperCase();
  const rawDays = Number.parseInt(searchParams.get("days") || "1", 10);
  const initialDays = Number.isFinite(rawDays) ? Math.max(1, Math.min(30, rawDays)) : 1;

  return (
    <MarketProvider ticker={ticker} initialDays={initialDays}>
      <DeskFrame>{children}</DeskFrame>
    </MarketProvider>
  );
}

function DeskFrame({ children }) {
  const { ticker, summary, pending, offline, reload, errors, autoRefreshing } = useMarket();
  const { user, logout, applyTheme } = useAuth();
  const pathname     = usePathname();
  const router       = useRouter();
  const searchParams = useSearchParams();

  const [draft, setDraft]         = useState(ticker);
  const [tickers, setTickers]     = useState(Object.keys(BENCHMARKS));
  const [online, setOnline]       = useState(null);
  const [version, setVersion]     = useState("");
  const [formError, setFormError] = useState("");
  const [theme, setTheme]         = useState("dark");
  const [searchOpen, setSearchOpen] = useState(false);
  const [sidebarW, setSidebarW]   = useState(SIDEBAR_DEFAULT);

  const isCollapsed        = sidebarW <= SIDEBAR_MIN + 4;
  const dragging           = useRef(false);
  const dragStartX         = useRef(0);
  const dragStartW         = useRef(SIDEBAR_DEFAULT);
  const searchContainerRef = useRef(null);

  /* outside-click closes dropdown */
  useEffect(() => {
    const onOut = (e) => {
      if (searchContainerRef.current && !searchContainerRef.current.contains(e.target))
        setSearchOpen(false);
    };
    document.addEventListener("mousedown", onOut);
    return () => document.removeEventListener("mousedown", onOut);
  }, []);

  /* sync theme */
  useEffect(() => {
    if (typeof document !== "undefined")
      setTheme(document.documentElement.dataset.theme || "dark");
  }, []);

  function toggleTheme() {
    const next = theme === "light" ? "dark" : "light";
    applyTheme(next);
    setTheme(next);
  }

  useEffect(() => { setDraft(ticker); }, [ticker]);

  /* tickers + version */
  useEffect(() => {
    let active = true;
    apiGet("/tickers").then((d) => { if (active && d?.tickers?.length) setTickers(d.tickers); }).catch(() => {});
    apiGet("/").then((d)         => { if (active && d?.version) setVersion(d.version); }).catch(() => {});
    return () => { active = false; };
  }, []);

  /* health ping */
  useEffect(() => {
    let active = true;
    const ping = async () => {
      try { await apiGet("/health"); if (active) setOnline(true); }
      catch { if (active) setOnline(false); }
    };
    ping();
    const id = setInterval(ping, 20000);
    return () => { active = false; clearInterval(id); };
  }, []);

  /* drag-to-resize */
  const onSplitterMouseDown = useCallback((e) => {
    e.preventDefault();
    dragging.current   = true;
    dragStartX.current = e.clientX;
    dragStartW.current = sidebarW;
    document.body.style.cursor     = "col-resize";
    document.body.style.userSelect = "none";
  }, [sidebarW]);

  useEffect(() => {
    const onMove = (e) => {
      if (!dragging.current) return;
      const delta = e.clientX - dragStartX.current;
      const next  = Math.max(SIDEBAR_MIN, Math.min(SIDEBAR_MAX, dragStartW.current + delta));
      setSidebarW(next);
    };
    const onUp = () => {
      if (!dragging.current) return;
      dragging.current               = false;
      document.body.style.cursor     = "";
      document.body.style.userSelect = "";
      /* snap to collapsed if dragged below 120 px */
      setSidebarW((w) => (w < 120 ? SIDEBAR_MIN : w));
    };
    document.addEventListener("mousemove", onMove);
    document.addEventListener("mouseup",   onUp);
    return () => {
      document.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseup",   onUp);
    };
  }, []);

  function toggleSidebar() {
    setSidebarW((w) => (w <= SIDEBAR_MIN + 4 ? SIDEBAR_DEFAULT : SIDEBAR_MIN));
  }

  function openTicker(next) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("ticker", next);
    router.push(`${pathname}?${params.toString()}`);
  }

  function onSubmit(e) {
    e.preventDefault();
    const symbol = draft.trim().toUpperCase();
    if (!/^[A-Z0-9][A-Z0-9.\-]{0,19}$/.test(symbol)) {
      setFormError("Use letters, numbers, and an optional dot or dash.");
      return;
    }
    setFormError("");
    openTicker(symbol);
  }

  const shown = tickers.includes(ticker) ? tickers : [ticker, ...tickers];
  const busy  = pending.summary || pending.history || pending.predict;
  const quote = Number(summary?.current_close);

  const trimmedDraft = draft.trim().toUpperCase();
  const searchMatches = Object.entries(BENCHMARKS)
    .filter(([sym, info]) => {
      if (!trimmedDraft) return true;
      const q = trimmedDraft;
      return (
        sym.toUpperCase().includes(q) ||
        info.name.toUpperCase().includes(q) ||
        (info.type || "").toUpperCase().includes(q) ||
        (info.exchange || "").toUpperCase().includes(q)
      );
    })
    .slice(0, 8);

  return (
    <div
      className={`app${isCollapsed ? " sidebar-collapsed" : ""}`}
      style={{ "--sidebar-w": `${sidebarW}px` }}
    >
      {/* ── Sidebar ── */}
      <aside
        className={`rail${isCollapsed ? " rail-closed" : " rail-open"}`}
        style={{ width: `${sidebarW}px`, minWidth: `${sidebarW}px`, maxWidth: `${sidebarW}px` }}
      >
        <div className="rail-header">
          {!isCollapsed && <Mark />}
          <button
            className="rail-toggle"
            type="button"
            onClick={toggleSidebar}
            aria-label={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            <span className="rail-toggle-icon">{isCollapsed ? "›" : "‹"}</span>
          </button>
        </div>

        <nav className="rail-nav" aria-label="Desk navigation">
          {LINKS.map(([href, icon, label]) => {
            const active = href === "/desk" ? pathname === "/desk" : pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={`${href}?ticker=${encodeURIComponent(ticker)}`}
                className={`rail-link${active ? " is-active" : ""}`}
                aria-current={active ? "page" : undefined}
                title={isCollapsed ? label : undefined}
              >
                <span className="rail-icon" aria-hidden="true">{icon}</span>
                {!isCollapsed && <span className="rail-label">{label}</span>}
              </Link>
            );
          })}
          {user?.role === "ADMIN" && (
            <Link
              href={`/desk/admin?ticker=${encodeURIComponent(ticker)}`}
              className={`rail-link${pathname.startsWith("/desk/admin") ? " is-active" : ""}`}
              title={isCollapsed ? "Admin" : undefined}
            >
              <span className="rail-icon" aria-hidden="true">🛡️</span>
              {!isCollapsed && <span className="rail-label">Admin</span>}
            </Link>
          )}
        </nav>

        {!isCollapsed && (
          <div className="watch">
            <p className="kicker">Benchmarks ({shown.length})</p>
            <div className="watch-list">
              {shown.map((symbol) => (
                <button
                  key={symbol}
                  type="button"
                  className={`watch-item${symbol === ticker ? " is-current" : ""}`}
                  onClick={() => openTicker(symbol)}
                  aria-pressed={symbol === ticker}
                >
                  <div className="watch-item-header">
                    <strong>{symbol}</strong>
                    <span className="watch-badge">
                      {BENCHMARKS[symbol]?.exchange || (symbol.endsWith(".NS") ? "NSE" : "US")}
                    </span>
                  </div>
                  <small>{benchmarkName(symbol)}</small>
                </button>
              ))}
            </div>
          </div>
        )}

        <p className="engine" title={isCollapsed ? (online ? "Engine online" : "Engine offline") : undefined}>
          <span className={`engine-dot${online ? " is-on" : online === false ? " is-off" : ""}`} />
          {!isCollapsed && (
            online === false ? "Engine offline"
              : online ? `Engine online${version ? ` · v${version}` : ""}`
              : "Checking engine"
          )}
        </p>
      </aside>

      {/* ── Drag splitter ── */}
      <div
        className="sidebar-splitter"
        onMouseDown={onSplitterMouseDown}
        aria-hidden="true"
        title="Drag to resize"
      >
        <span className="splitter-dots" aria-hidden="true">⋮</span>
      </div>

      {/* ── Main workspace ── */}
      <div className="workspace">
        <a className="skip" href="#content">Skip to content</a>

        <header className="topbar">
          <button
            className="rail-toggle-mobile btn btn-small"
            type="button"
            onClick={toggleSidebar}
            aria-label="Toggle sidebar"
          >☰</button>

          <form className="search search-autocomplete" onSubmit={onSubmit} ref={searchContainerRef}>
            <label className="sr" htmlFor="ticker-search">Symbol</label>
            <div className="search-box-wrap">
              <input
                id="ticker-search"
                value={draft}
                onChange={(e) => { setDraft(e.target.value.toUpperCase()); setSearchOpen(true); }}
                onFocus={() => setSearchOpen(true)}
                onKeyDown={(e) => { if (e.key === "Escape") setSearchOpen(false); }}
                placeholder="Search symbol (e.g. AAPL, TSLA, INFY.NS)"
                spellCheck="false"
                autoCapitalize="characters"
                autoComplete="off"
                aria-describedby={formError ? "ticker-error" : undefined}
              />
              <button className="btn btn-primary btn-small" type="submit">Open</button>

              {searchOpen && (
                <div className="search-dropdown" role="listbox">
                  <div className="search-dropdown-header">
                    <span>Stock Symbols &amp; Types</span>
                    {trimmedDraft && <small>Filter: {trimmedDraft}</small>}
                  </div>
                  {searchMatches.map(([sym, info]) => (
                    <div
                      key={sym}
                      className="search-item"
                      role="option"
                      aria-selected={sym === ticker}
                      onMouseDown={(e) => { e.preventDefault(); setDraft(sym); setSearchOpen(false); openTicker(sym); }}
                    >
                      <div className="search-item-left">
                        <strong className="search-item-symbol">{sym}</strong>
                        <span className="search-item-name">{info.name}</span>
                      </div>
                      <div className="search-item-right">
                        <span className="search-type-badge">{info.type || "Stock"}</span>
                        <span className="search-exchange-badge">{info.exchange}</span>
                        <span className="search-currency-tag">{info.currency}</span>
                      </div>
                    </div>
                  ))}
                  {trimmedDraft && !searchMatches.some(([s]) => s === trimmedDraft) && (
                    <div
                      className="search-item search-item-custom"
                      role="option"
                      onMouseDown={(e) => { e.preventDefault(); setSearchOpen(false); openTicker(trimmedDraft); }}
                    >
                      <div className="search-item-left">
                        <strong className="search-item-symbol">{trimmedDraft}</strong>
                        <span className="search-item-name">Predict custom global stock symbol</span>
                      </div>
                      <div className="search-item-right">
                        <span className="search-type-badge search-custom-badge">Custom</span>
                        <span className="search-exchange-badge">Predict →</span>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
            {formError && <p id="ticker-error" className="form-error" role="alert">{formError}</p>}
          </form>

          <div className="top-actions">
            {Number.isFinite(quote) && (
              <p className="top-quote">
                <span className="ticker-badge" style={{ marginRight: 6 }}>{ticker}</span>
                <b>{money(summary.currency, summary.current_close)}</b>
                <span className={summary.is_positive ? "delta delta-up" : "delta delta-down"}>
                  {signedPct(summary.change_percent)}
                </span>
              </p>
            )}
            <button className="btn btn-small" type="button" onClick={reload} disabled={busy}>
              {busy ? "Working…" : "Refresh"}
            </button>
            <span className={`live-badge${autoRefreshing ? " live-badge-pulse" : ""}`} title="Auto-refreshes every 60 s">
              <span className="live-dot" />
              {autoRefreshing ? "Updating…" : "Live"}
            </span>
            <button
              className="btn btn-small theme-toggle-btn"
              type="button"
              onClick={toggleTheme}
              title={theme === "light" ? "Switch to Night" : "Switch to Day"}
              aria-label="Toggle theme"
            >
              <span className="theme-icon" aria-hidden="true">{theme === "light" ? "🌙" : "☀️"}</span>
            </button>
            <button className="btn btn-small" type="button"
              onClick={() => logout().then(() => router.push("/login"))}>
              Sign out
            </button>
          </div>
        </header>

        {offline && (
          <div className="banner" role="alert">
            <strong>The forecast engine is not running.</strong>
            <p>Start it with <code>python app.py</code> in the backend folder.</p>
          </div>
        )}
        {!offline && errors.summary && !pending.summary && (
          <div className="banner" role="alert">{errors.summary}</div>
        )}
        {summary?.data_source && (
          <p className="source-line">
            {summary.data_source === "live" ? "Daily bars from the market feed."
              : "Market feed unavailable — using calibrated offline series."}
            {user ? ` Signed in as ${user.full_name}.` : ""}
          </p>
        )}

        <main id="content" className="canvas" aria-busy={busy}>
          {children}
          <p className="disclaimer">{DISCLAIMER}</p>
        </main>
      </div>
    </div>
  );
}
