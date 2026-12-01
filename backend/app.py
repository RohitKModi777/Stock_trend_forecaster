"""
StockTrend forecasting API and account service.

Market routes keep their original paths and payload fields.
Account routes live under /api.
"""

import os
from pathlib import Path

from flask import Flask, jsonify, request
from flask_cors import CORS

from ml.data_loader import ASSET_PROFILES
from ml.predictor import get_history, get_summary, predict_stock
from routes.account_routes import account_bp
from routes.admin_routes import admin_bp
from routes.auth_routes import auth_bp
from services.forecast_log import save_forecast_quietly
from services.models import db


def load_env_file():
    path = Path(__file__).resolve().parent / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def create_app():
    load_env_file()
    app = Flask(__name__)
    env = os.environ.get("APP_ENV", "development")
    secret = os.environ.get("SECRET_KEY")
    if not secret:
        if env == "production":
            raise RuntimeError("SECRET_KEY is required when APP_ENV=production")
        secret = "dev-only-change-me"
    mongo_uri = os.environ.get("MONGO_URI", "").strip()
    mongo_db = os.environ.get("MONGO_DB", "stocktrend").strip() or "stocktrend"
    env_db_url = os.environ.get("DATABASE_URL", "").strip()
    if mongo_uri and not env_db_url.startswith("postgres"):
        database_url = "sqlite:///:memory:"
    else:
        default_db = Path(__file__).resolve().parent / "var" / "stocktrend.db"
        default_db.parent.mkdir(exist_ok=True)
        database_url = env_db_url or f"sqlite:///{default_db.as_posix()}"
    if database_url.startswith("postgres://"):
        database_url = "postgresql://" + database_url[len("postgres://"):]
    if database_url.startswith("sqlite:///") and not database_url.startswith("sqlite:////") and database_url != "sqlite:///:memory:":
        raw_db_path = database_url[len("sqlite:///"):]
        if not (len(raw_db_path) > 2 and raw_db_path[1] == ":"):
            resolved_db = (Path(__file__).resolve().parent / raw_db_path).resolve()
            resolved_db.parent.mkdir(parents=True, exist_ok=True)
            database_url = f"sqlite:///{resolved_db.as_posix()}"
    is_render = os.environ.get("RENDER", "").lower() in {"1", "true", "yes"}
    is_prod = env == "production" or is_render
    default_frontend = "https://stock-trend-forecaster-nine.vercel.app" if is_prod else "http://localhost:3000"
    default_cors = "https://stock-trend-forecaster-nine.vercel.app,http://localhost:3000" if is_prod else "http://localhost:3000"
    brevo_key = os.environ.get("BREVO_API_KEY", "").strip()
    resend_key = os.environ.get("RESEND_API_KEY", "").strip()
    apps_script_url = os.environ.get("APPS_SCRIPT_MAIL_URL", "").strip()
    default_mail_backend = (
        "brevo_api" if brevo_key
        else "apps_script" if apps_script_url
        else "resend_api" if resend_key
        else "smtp" if os.environ.get("SMTP_HOST")
        else "file"
    )
    app.config.update(
        SECRET_KEY=secret,
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        FRONTEND_URL=os.environ.get("FRONTEND_URL") or default_frontend,
        COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "1" if is_prod else "0") == "1",
        TRUST_PROXY=os.environ.get("TRUST_PROXY", "1" if is_prod else "0") == "1",
        MAIL_BACKEND=os.environ.get("MAIL_BACKEND") or default_mail_backend,
        MAIL_FROM=os.environ.get("MAIL_FROM", "StockTrend <noreply@localhost>"),
        MAIL_OUTBOX_DIR=os.environ.get("MAIL_OUTBOX_DIR", str(Path(__file__).resolve().parent / "var" / "outbox")),
        BREVO_API_KEY=brevo_key,
        RESEND_API_KEY=resend_key,
        APPS_SCRIPT_MAIL_URL=apps_script_url,
        MONGO_URI=mongo_uri,
        MONGO_DB=mongo_db,
        SMTP_HOST=os.environ.get("SMTP_HOST", ""),
        SMTP_PORT=int(os.environ.get("SMTP_PORT", "587")),
        SMTP_USERNAME=os.environ.get("SMTP_USERNAME", ""),
        SMTP_PASSWORD=os.environ.get("SMTP_PASSWORD", ""),
        SMTP_USE_TLS=os.environ.get("SMTP_USE_TLS", "1") == "1",
        TESTING=env == "test",
    )
    origins = [item.strip() for item in os.environ.get("CORS_ORIGINS", default_cors).split(",") if item.strip()]
    CORS(app, resources={r"/*": {"origins": origins}}, supports_credentials=True)
    db.init_app(app)
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(account_bp, url_prefix="/api")
    app.register_blueprint(admin_bp, url_prefix="/api")

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.errorhandler(500)
    def handle_500(e):
        app.logger.exception("500 internal server error: %s", e)
        return jsonify({"ok": False, "error": "Internal server error occurred."}), 500

    @app.errorhandler(Exception)
    def handle_unhandled_exception(e):
        from werkzeug.exceptions import HTTPException
        if isinstance(e, HTTPException):
            return jsonify({"ok": False, "error": e.description}), e.code
        app.logger.exception("Unhandled server exception: %s", e)
        return jsonify({"ok": False, "error": f"Server error: {str(e)}"}), 500

    @app.get("/")
    def index():
        return jsonify({
            "status": "online",
            "service": "StockTrend AI Telemetry & Quantitative Forecasting Engine",
            "version": "4.3.0",
            "endpoints": {
                "/predict?ticker={ticker}": "Multi-model next-day price forecast and corridors",
                "/history?ticker={ticker}": "Trailing session audit trail and forecast validation logs",
                "/summary?ticker={ticker}": "Market summary, 52-week bounds, and day volume",
                "/tickers": "List of calibrated benchmark stock assets",
                "/api/auth/*": "Accounts, sessions, email confirmation, and password reset",
            },
            "default_benchmark": "AAPL",
            "supported_models": ["TimesFM 3.0", "LSTM (Keras)", "ARIMA"],
            "notes": [
                "Ensemble weights: TimesFM 3.0 (40%), LSTM (35%), ARIMA (25%).",
                "Confidence is heuristic, not a calibrated probability.",
                "history rows are reconstructed illustrations unless record_kind is stored_forecast.",
            ],
        })

    @app.get("/health")
    def health():
        return jsonify({"status": "healthy"}), 200

    @app.get("/tickers")
    def get_tickers():
        profiles = [
            {
                "symbol": symbol,
                "name": profile.get("fullName", symbol),
                "exchange": profile.get("exchange", "NASDAQ/NSE"),
                "currency": profile.get("currency", "$")
            }
            for symbol, profile in ASSET_PROFILES.items()
        ]
        return jsonify({
            "tickers": list(ASSET_PROFILES.keys()),
            "profiles": profiles
        }), 200

    @app.get("/predict")
    def predict_endpoint():
        ticker = request.args.get("ticker", "AAPL").strip()
        try:
            days = int(request.args.get("days", "1"))
            days = max(1, min(days, 30))
        except (ValueError, TypeError):
            days = 1
        try:
            data = predict_stock(ticker, days=days)
        except Exception as exc:
            app.logger.error("Error forecasting %s: %s", ticker, exc)
            return jsonify({
                "error": f"Failed to compute prediction for ticker '{ticker}': {exc}",
                "ticker": ticker,
            }), 500
        save_forecast_quietly(data)
        return jsonify(data), 200

    @app.get("/history")
    def history_endpoint():
        ticker = request.args.get("ticker", "AAPL").strip()
        try:
            return jsonify(get_history(ticker)), 200
        except Exception as exc:
            app.logger.error("Error fetching history for %s: %s", ticker, exc)
            return jsonify({
                "error": f"Failed to retrieve history for ticker '{ticker}': {exc}",
                "ticker": ticker,
            }), 500

    @app.get("/summary")
    def summary_endpoint():
        ticker = request.args.get("ticker", "AAPL").strip()
        try:
            return jsonify(get_summary(ticker)), 200
        except Exception as exc:
            app.logger.error("Error fetching summary for %s: %s", ticker, exc)
            return jsonify({
                "error": f"Failed to retrieve summary for ticker '{ticker}': {exc}",
                "ticker": ticker,
            }), 500

    with app.app_context():
        if mongo_uri:
            from services.mongo_db import get_db
            get_db()
        else:
            db.create_all()
        app.extensions.setdefault("mail_outbox", [])
        app.extensions.setdefault("rate_limits", {})

    return app


app = create_app()
application = app

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"[*] StockTrend API running on http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=False)
