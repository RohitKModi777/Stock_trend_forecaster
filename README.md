# StockTrend

Multi-user forecasting desk. The Flask service keeps the existing market routes and adds accounts, email confirmation, password reset, watchlists, and stored forecasts. The Next.js app is the signed-in product.

Quotes stay in the listing currency. Confidence is a heuristic. Reconstructed history tables are labeled and are not an accuracy score. TimesFM is registered configuration and is not in the blend.

## Local setup

From `backend`, with Python 3.11+:

```bash
python -m pip install -r requirements.txt
copy .env.example .env
python app.py
```

Set `SECRET_KEY` in `.env` before sharing the machine. Leave `SMTP_HOST` empty to write mail to `backend/var/outbox`. To send real mail, set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `MAIL_FROM`.

Create the first administrator without putting the password in source:

```bash
set ADMIN_EMAIL=you@example.com
set ADMIN_PASSWORD=A-long-password-1
set ADMIN_NAME=Platform Admin
python manage.py create-admin
```

From `frontend`:

```bash
npm install
npm run dev
```

Open http://localhost:3000. The app proxies `/backend` to http://127.0.0.1:8000 and keeps the session cookie on the site origin.

The API creates missing database tables automatically on startup for SQLite and configured SQL stores.

Tests:

```bash
python -m pytest tests -q
```

## Production notes

- Set `APP_ENV=production`, a long `SECRET_KEY`, and `COOKIE_SECURE=1` behind HTTPS.
- Set `MONGO_URI` and `MONGO_DB` to persist all users, sessions, tokens, watchlists, and forecasts in MongoDB (no SQL database required), or point `DATABASE_URL` at PostgreSQL.
- Set `FRONTEND_URL` and `CORS_ORIGINS` to the public site origin.
- Serve Flask with the existing Gunicorn command in `Dockerfile`.
- Serve the Next.js app with `npm run build` and `npm run start`. Set `API_URL` to the private address of the API so the proxy can reach it.
- Do not commit `.env`.

Market routes remain `GET /health`, `/tickers`, `/predict`, `/history`, and `/summary`. Account routes are under `/api`.
