# StockTrend

**StockTrend** is a full-stack stock & crypto market telemetry and multi-day closing-price forecasting platform. It pairs a **Next.js 15 App Router** frontend with a **Flask** forecasting API, **MongoDB Atlas** persistence, and lightweight **NumPy** inference for **Google TimesFM 3.0**, **LSTM**, and **ARIMA**.

> **Disclaimer:** Model outputs, directional regimes, and confidence readings are research estimates, not financial or investment advice.

---

## Live Deployment

- **Frontend (Vercel):** `https://stock-trend-forecaster-nine.vercel.app`
- **Backend (Render):** `https://stock-trend-forecaster-tzaj.onrender.com`

---

## Architecture & Request Flow

1. **Same-Origin Proxy:** The browser communicates only with Next.js (`/backend/*`). [route.jsx](frontend/app/backend/%5B%5B...path%5D%5D/route.jsx) forwards requests, HTTP-only session cookies (`st_session`), CSRF tokens (`st_csrf` / `X-CSRF-Token`), and `X-Forwarded-For` headers to `API_URL`.
2. **Authentication & Security:** Password hashing (`scrypt`), signed/hashed HTTP-only session tokens, single-use 24h email verification tokens, 30-min password-reset tokens, per-IP rate limiting, and CSRF double-submit verification live in [security.py](backend/services/security.py) and [auth_routes.py](backend/routes/auth_routes.py).
3. **Database Persistence:** [store.py](backend/services/store.py) uses **MongoDB** (`MONGO_URI` / `MONGO_DB`) as the primary store for all users, preferences, sessions, verification/reset tokens, watchlists, and forecast history records. SQLAlchemy (`SQLite` in-memory or `DATABASE_URL`) is used only as an offline fallback when `MONGO_URI` is unset (e.g., isolated `pytest` runs).
4. **Email Delivery:** [emailer.py](backend/services/emailer.py) supports HTTPS port-443 APIs (`BREVO_API_KEY`, `APPS_SCRIPT_MAIL_URL`, `RESEND_API_KEY`) as well as SMTP (`SMTP_HOST`, ports `587`, `465` SSL, and automatic Brevo `2525` fallback) and local JSON outbox (`backend/var/outbox`) when no mail provider is configured.

---

## Project Structure

```text
├── README.md
├── backend/
│   ├── app.py                     # Flask app factory, CORS, error handlers & market routes
│   ├── manage.py                  # CLI: `python manage.py create-admin`
│   ├── requirements.txt           # Production & test Python dependencies
│   ├── Dockerfile                 # python:3.11-slim + gunicorn (1 worker, 2 threads, MALLOC_ARENA_MAX=2)
│   ├── routes/
│   │   ├── auth_routes.py         # /api/auth/* (register, verify, login, logout, reset, password)
│   │   ├── account_routes.py      # /api/watchlist, /api/account*, /api/forecasts, /api/history-at
│   │   └── admin_routes.py        # /api/admin/stats, /api/admin/users*
│   ├── services/
│   │   ├── store.py               # Unified MongoDB-first persistence layer (+ SQLAlchemy fallback)
│   │   ├── mongo_db.py            # MongoDB Atlas client, indexes & saved-forecasts helpers
│   │   ├── models.py              # SQLAlchemy ORM models & UTC timestamp helper
│   │   ├── security.py            # Password hashing, CSRF, sessions, rate-limits & validators
│   │   ├── emailer.py             # Brevo API, Apps Script, Resend API, SMTP & file outbox mailer
│   │   └── forecast_log.py        # Logs forecast runs per user/session
│   ├── ml/
│   │   ├── data_loader.py         # yfinance 1y/2y market fetcher, 23 asset profiles & offline fallback
│   │   ├── model_selector.py      # TimesFM 3.0 + NumPy LSTM + cached ARIMA + 1-30D GBM paths
│   │   └── predictor.py           # Orchestrates predictions, drivers & reconstructed audit rows
│   ├── models/
│   │   ├── timesfm_config.json    # TimesFM 3.0 context/horizon configuration
│   │   ├── lstm_model.keras       # Trained Keras LSTM architecture & weights
│   │   ├── lstm_scaler.pkl        # Trained MinMaxScaler for AAPL price deltas
│   │   ├── lstm_weights.npz       # Lightweight NumPy weights exported from lstm_model.keras (~20 KB)
│   │   ├── arima_model.pkl        # Trained statsmodels ARIMA model
│   │   └── arima_cache.json       # Lightweight cached 1-step ARIMA delta for low-RAM hosts
│   └── tests/
│       ├── conftest.py            # Isolated SQLite + memory-mailer pytest fixtures
│       └── test_auth.py           # Auth, verification, reset, watchlist & history contract tests
└── frontend/
    ├── vercel.json                # Vercel Next.js build & `.next` output config
    ├── next.config.mjs            # Next.js config (`reactStrictMode: false`, `.jsx` extensions)
    ├── package.json               # Next.js 15 + React 19 scripts
    ├── public/icon.svg            # App icon
    ├── app/
    │   ├── layout.jsx             # Root layout, Outfit/Newsreader fonts & theme boot script
    │   ├── page.jsx               # Public landing page
    │   ├── login/ register/ check-email/ verify-email/ forgot-password/ reset-password/
    │   ├── backend/[[...path]]/route.jsx  # Same-origin proxy to Flask `API_URL` (60s timeout)
    │   └── desk/                  # Signed-in terminal routes (Overview, Explore, Forecast, Models, Market, Audit, Watchlist, Settings, Admin)
    ├── components/                # DeskShell, MarketProvider, AuthProvider, Charts, Views
    └── lib/                       # api.jsx, auth.jsx, assets.jsx, format.jsx
```

---

## Forecasting Engine & Models

- **Ensemble Weights:**
  - **Google TimesFM 3.0 (`40%`):** Context patch normalization & multi-scale trend projection (`timesfm_config.json`).
  - **LSTM Neural Network (`35%`):** 30-day delta sequence network (`LSTM(32) → Dropout → Dense(16, relu) → Dense(1)`), price-ratio transfer scaled for non-AAPL symbols. Runs via pure-NumPy using `lstm_weights.npz` (exact match to Keras within `1e-9`) so cloud hosts stay well below 512 MB RAM without loading TensorFlow.
  - **ARIMA (`25%`):** Uses `arima_cache.json` (`arima_model.pkl` 1-step delta) for `AAPL` and 20-day mean drift for other tickers.
- **Multi-Day Horizon (`1D` – `30D`):** `/predict?ticker=<SYMBOL>&days=<1..30>` anchors Day 1 to the ensemble close and projects forward trading sessions via Geometric Brownian Motion with $\sqrt{t}$-scaled $1\sigma$ (68%) and $2\sigma$ (95%) corridors.
- **Supported Tickers:** 23 calibrated benchmarks across US equities (`NASDAQ`, `NYSE Arca`), Indian NSE equities (`.NS`, including `TMPV.NS`), and Crypto (`BTC-USD`), plus any live symbol recognized by `yfinance`.

---

## Local Development Setup

### 1. Backend (`backend/`)
With Python 3.11+:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `backend/.env`:

```ini
APP_ENV=development
SECRET_KEY=replace-with-a-long-random-string
FRONTEND_URL=http://localhost:3000
CORS_ORIGINS=http://localhost:3000
COOKIE_SECURE=0
TRUST_PROXY=0

# Primary MongoDB persistence (leave empty to fall back to local SQLite)
MONGO_URI=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/
MONGO_DB=stocktrend

# Email (choose ONE: BREVO_API_KEY, APPS_SCRIPT_MAIL_URL, RESEND_API_KEY, or SMTP_*)
MAIL_FROM=StockTrend <you@gmail.com>
SMTP_HOST=smtp-relay.brevo.com
SMTP_PORT=587
SMTP_USERNAME=<brevo-smtp-login>
SMTP_PASSWORD=<brevo-smtp-key>
SMTP_USE_TLS=1
```

Start the API (`http://127.0.0.1:8000`):

```powershell
python app.py
```

Create or promote an admin user without storing passwords in source control:

```powershell
$env:ADMIN_EMAIL="admin@example.com"
$env:ADMIN_PASSWORD="YourStrongPassword1"
$env:ADMIN_NAME="Platform Admin"
python manage.py create-admin
```

*(Note: Passwords must be 10–128 characters and include uppercase, lowercase, and a number.)*

Run backend tests:

```powershell
python -m pytest tests -q
```

### 2. Frontend (`frontend/`)

Create `frontend/.env`:

```ini
API_URL=http://127.0.0.1:8000
```

Install dependencies and run the dev server (`http://localhost:3000`):

```powershell
cd frontend
npm install
npm run dev
```

*(The `dev` script clears `frontend/.next` automatically before starting `next dev` to prevent stale webpack chunk errors after production builds.)*

---

## API Endpoints

### Market & Health Routes
- `GET /` — Service status, version (`4.3.0`), endpoints, and supported models
- `GET /health` — Health check (`{"status": "healthy"}`)
- `GET /tickers` — List of benchmark symbols & metadata
- `GET /summary?ticker=AAPL` — Latest close, previous close, open, day range, 52-week range, volume, currency
- `GET /predict?ticker=AAPL&days=1` — Model prints (`timesfm`, `lstm`, `arima`, `ensemble`), `1..30` day projections, corridors, drivers, and validation logs
- `GET /history?ticker=AAPL` — 90-day OHLCV series + reconstructed illustration table
- `GET /api/history-at?ticker=AAPL&date=YYYY-MM-DD` — Nearest trading session OHLC + 60-day window

### Auth, Account & Admin Routes (`/api/*`)
- **Auth (`/api/auth/*`):** `GET /csrf`, `POST /register`, `POST /login`, `POST /logout`, `GET /me`, `POST /refresh`, `POST /verify-email`, `POST /resend-verification`, `POST /forgot-password`, `POST /reset-password`, `POST /change-password`
- **Account (`/api/*`):** `GET /watchlist`, `POST /watchlist`, `DELETE /watchlist/<item_id>`, `PUT /account/preferences`, `PATCH /account`, `POST /account/email`, `GET /forecasts`, `GET/POST/DELETE /saved-forecasts`
- **Admin (`/api/admin/*`):** `GET /admin/stats`, `GET /admin/users`, `POST /admin/users/<user_id>/active`, `POST /admin/users/<user_id>/role`

---

## Production Deployment Notes

### Frontend on Vercel
- **Root Directory:** `frontend`
- **Framework Preset:** `Next.js`
- **Output Directory:** `.next` (do not override to `dist`; configured in [frontend/vercel.json](frontend/vercel.json))
- **Environment Variables:**
  - `API_URL` = `https://stock-trend-forecaster-tzaj.onrender.com` (no trailing `/`)

### Backend on Render (Docker)
- **Root Directory:** `backend`
- **Runtime:** Docker (uses [backend/Dockerfile](backend/Dockerfile))
- **Environment Variables:**
  - `APP_ENV` = `production`
  - `SECRET_KEY` = strong random 32+ char string
  - `FRONTEND_URL` = `https://stock-trend-forecaster-nine.vercel.app`
  - `CORS_ORIGINS` = `https://stock-trend-forecaster-nine.vercel.app`
  - `COOKIE_SECURE` = `1`
  - `TRUST_PROXY` = `1`
  - `MONGO_URI` = MongoDB Atlas connection string
  - `MONGO_DB` = `stocktrend`
  - `MAIL_FROM` = `StockTrend <you@gmail.com>`
  - **Email on Render Free Tier:** Render blocks outbound SMTP ports `25`, `465`, and `587`. Use **`SMTP_PORT=2525`** (Brevo STARTTLS) or preferably an **HTTPS port-443** provider:
    - `BREVO_API_KEY` (`xkeysib-...` with **Authorized IPs** deactivated in Brevo → **Security → Authorised IPs**), **or**
    - `APPS_SCRIPT_MAIL_URL` (Google Apps Script Web App URL)

---

## Troubleshooting Quick Reference

- **Brevo "Authorize IP address" emails:** In Brevo → **Security → Authorised IPs**, deactivate **Blocking unauthorized IP addresses** for both **API keys** and **SMTP keys**.
- **Next.js `Cannot find module './XXX.js'` or `__webpack_modules__` error:** Stop `next dev`, delete `frontend/.next`, and run `npm run dev` again.
- **Render 512 MB OOM:** Ensure `backend/requirements.txt` does **not** install `tensorflow`/`keras`/`statsmodels`, and keep `lstm_weights.npz` + `arima_cache.json` inside `backend/models/`.
- **Do not commit secrets:** Never commit `backend/.env` or `frontend/.env`.
