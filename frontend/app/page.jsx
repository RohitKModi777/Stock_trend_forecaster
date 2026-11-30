import Link from "next/link";
import { Mark } from "../components/Mark";
import { LivePreview } from "../components/LivePreview";
import { ThemeToggle } from "../components/ThemeToggle";
import { BENCHMARKS, DISCLAIMER, MODEL_BLEND } from "../lib/assets";

export default function HomePage() {
  return (
    <div className="site">
      <header className="site-nav">
        <Mark />
        <nav className="nav-links" aria-label="Primary">
          <a href="#method">Method</a>
          <a href="#models">Models</a>
          <a href="#coverage">Coverage</a>
          <ThemeToggle />
          <Link href="/login">Sign in</Link>
          <Link className="btn btn-primary btn-small" href="/register">Create account</Link>
        </nav>
      </header>

      <section className="hero">
        <div>
          <p className="kicker">Forecasting desk</p>
          <h1>The next close, with the work shown beside it.</h1>
          <p className="lede">
            StockTrend reads a year of daily prices, blends four models, and publishes a next-session close, a direction, and a band around that close. Every name can be checked against the sessions that already settled.
          </p>
          <div className="hero-actions">
            <Link className="btn btn-primary" href="/desk?ticker=AAPL">Open the desk</Link>
            <a className="btn" href="#method">See the method</a>
          </div>
        </div>
        <LivePreview />
      </section>

      <section className="section" id="method">
        <div className="section-head">
          <p className="kicker">Method</p>
          <h2>Three steps, then a number you can audit.</h2>
        </div>
        <div className="steps">
          <article className="feature">
            <span>01</span>
            <h3>A year of daily prices</h3>
            <p>The engine asks the market feed for the symbol. If that feed is unreachable, it answers from a calibrated offline series so the desk still returns a read.</p>
          </article>
          <article className="feature">
            <span>02</span>
            <h3>Four separate prints</h3>
            <p>LSTM and ARIMA read price changes. Ridge and gradient boosting read lags, moving averages, returns, and short-horizon volatility.</p>
          </article>
          <article className="feature">
            <span>03</span>
            <h3>One published blend</h3>
            <p>Weights of 35, 30, 20, and 15 set the ensemble close. Direction and the 1σ and 2σ corridors are taken from that blend, not from a single model.</p>
          </article>
        </div>
      </section>

      <section className="section" id="models">
        <div className="section-head">
          <p className="kicker">Models</p>
          <h2>The blend the desk actually publishes.</h2>
          <p>LSTM weights shipped with this project are the Apple benchmark. Other symbols reuse them through a price-scaled transfer. The tree models refit on the symbol in front of you.</p>
        </div>
        <div className="weights">
          {MODEL_BLEND.map((model) => (
            <div className="weight-row" key={model.key}>
              <span>{model.label}</span>
              <span className="weight-bar" aria-hidden="true">
                <span style={{ width: `${model.weight}%` }} />
              </span>
              <b>{model.weight}%</b>
            </div>
          ))}
        </div>
        <p className="footnote">
          A TimesFM 3.0 profile is registered with the engine. It is not part of the published blend.
        </p>
      </section>

      <section className="section" id="coverage">
        <div className="section-head">
          <p className="kicker">Coverage</p>
          <h2>All benchmark assets calibrated with symbol.</h2>
          <p>These benchmark assets are registered in the engine. Any other stock or crypto symbol the feed recognizes (NYSE, NASDAQ, NSE) can be opened from the desk search.</p>
        </div>
        <div className="coverage">
          {Object.entries(BENCHMARKS).map(([symbol, info]) => (
            <Link key={symbol} href={`/desk?ticker=${encodeURIComponent(symbol)}`} className="coverage-card">
              <div className="coverage-head">
                <strong className="coverage-symbol">{symbol}</strong>
                <span className="coverage-badge">{info.exchange}</span>
              </div>
              <span className="coverage-name">{info.name}</span>
              <small className="coverage-currency">{info.currency} · Calibrated</small>
            </Link>
          ))}
        </div>
      </section>

      <footer className="site-footer">
        <div className="footer-grid">
          <div className="footer-brand">
            <Mark />
            <p className="footer-tagline">
              AI-powered next-session close forecasting. Four models, one auditable blend, full uncertainty corridors.
            </p>
            <p className="footer-disclaimer">{DISCLAIMER}</p>
          </div>

          <div className="footer-col">
            <p className="footer-col-title">Platform</p>
            <ul className="footer-links">
              <li><Link href="/desk">Forecasting Desk</Link></li>
              <li><Link href="/desk/explore">Explore Benchmarks</Link></li>
              <li><Link href="/desk/forecast">Predictions</Link></li>
              <li><Link href="/desk/market">Market Overview</Link></li>
              <li><Link href="/desk/audit">Audit Trail</Link></li>
            </ul>
          </div>

          <div className="footer-col">
            <p className="footer-col-title">Account</p>
            <ul className="footer-links">
              <li><Link href="/register">Create account</Link></li>
              <li><Link href="/login">Sign in</Link></li>
              <li><Link href="/forgot-password">Forgot password</Link></li>
              <li><Link href="/desk/settings">Settings</Link></li>
              <li><Link href="/desk/watchlist">Watchlist</Link></li>
            </ul>
          </div>

          <div className="footer-col">
            <p className="footer-col-title">Models</p>
            <ul className="footer-links">
              <li>
                <span className="footer-model-dot" style={{ background: "#9ebfff" }} />
                LSTM Neural Network <em>35%</em>
              </li>
              <li>
                <span className="footer-model-dot" style={{ background: "#e7c27a" }} />
                ARIMA Autoregressive <em>25%</em>
              </li>
              <li>
                <span className="footer-model-dot" style={{ background: "#3ddc97" }} />
                TimesFM 3.0 Config <em>40%</em>
              </li>
              <li>
                <span className="footer-model-dot" style={{ background: "#c8a0f8" }} />
                Ridge · GradientBoost
              </li>
            </ul>
          </div>

          <div className="footer-col">
            <p className="footer-col-title">Coverage</p>
            <ul className="footer-links">
              <li>NASDAQ · NYSE equities</li>
              <li>NSE India stocks</li>
              <li>Crypto (BTC, ETH…)</li>
              <li>{Object.keys(BENCHMARKS).length} calibrated benchmarks</li>
              <li>Any live feed ticker</li>
            </ul>
          </div>
        </div>

        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} StockTrend</span>
          <span className="footer-sep">·</span>
          <span>For research &amp; educational use only</span>
          <span className="footer-sep">·</span>
          <span>Not investment advice — always do your own research</span>
          <span className="footer-sep">·</span>
          <span>Model output may not reflect actual market conditions</span>
        </div>
      </footer>
    </div>
  );
}
