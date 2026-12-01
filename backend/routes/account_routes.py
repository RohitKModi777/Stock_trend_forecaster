from flask import Blueprint, jsonify, request

from ml.data_loader import fetch_stock_data
from routes.auth_routes import _frontend, _issue_verification
from services.emailer import send_email, verification_message
from services.models import ForecastRecord, User, UserPreference, WatchlistItem, db, utcnow
from services.mongo_db import (
    save_user_forecast, get_saved_forecasts, delete_saved_forecast,
    delete_all_saved_forecasts, mongo_available,
    add_watchlist_mongo, remove_watchlist_by_ticker_mongo, upsert_user,
)
from services.security import public_user, require_user, validate_email, validate_name, validate_ticker, verify_password

account_bp = Blueprint("account", __name__)


def _prefs(user) -> UserPreference:
    if user.preferences is None:
        user.preferences = UserPreference(user_id=user.id)
        db.session.add(user.preferences)
    return user.preferences


@account_bp.get("/watchlist")
@require_user()
def list_watchlist():
    rows = WatchlistItem.query.filter_by(user_id=request.user.id).order_by(WatchlistItem.created_at.desc()).all()
    return jsonify({
        "ok": True,
        "items": [
            {"id": row.id, "ticker": row.ticker, "created_at": row.created_at.isoformat() + "Z"}
            for row in rows
        ],
    })


@account_bp.post("/watchlist")
@require_user()
def add_watchlist():
    ticker = validate_ticker((request.get_json(silent=True) or {}).get("ticker", ""))
    if not ticker:
        return jsonify({"ok": False, "error": "Enter a valid symbol."}), 400
    existing = WatchlistItem.query.filter_by(user_id=request.user.id, ticker=ticker).first()
    if existing:
        return jsonify({"ok": True, "item": {"id": existing.id, "ticker": existing.ticker}}), 200
    row = WatchlistItem(user_id=request.user.id, ticker=ticker)
    db.session.add(row)
    db.session.commit()
    add_watchlist_mongo(request.user.id, ticker)
    return jsonify({"ok": True, "item": {"id": row.id, "ticker": row.ticker}}), 201


@account_bp.delete("/watchlist/<int:item_id>")
@require_user()
def delete_watchlist(item_id: int):
    row = db.session.get(WatchlistItem, item_id)
    if row is None or row.user_id != request.user.id:
        return jsonify({"ok": False, "error": "That watchlist entry was not found.", "code": "NOT_FOUND"}), 404
    ticker = row.ticker
    db.session.delete(row)
    db.session.commit()
    remove_watchlist_by_ticker_mongo(request.user.id, ticker)
    return jsonify({"ok": True})


@account_bp.put("/account/preferences")
@require_user()
def update_preferences():
    body = request.get_json(silent=True) or {}
    prefs = _prefs(request.user)
    theme = body.get("theme", prefs.theme)
    if theme not in {"dark", "light"}:
        return jsonify({"ok": False, "error": "Theme must be dark or light."}), 400
    ticker = body.get("default_ticker", prefs.default_ticker)
    cleaned = validate_ticker(ticker) if ticker else None
    if not cleaned:
        return jsonify({"ok": False, "error": "Choose a valid default symbol."}), 400
    currency = (body.get("preferred_currency") or prefs.preferred_currency or "USD").upper()
    if currency not in {"USD", "INR"}:
        return jsonify({"ok": False, "error": "Preferred currency must be USD or INR."}), 400
    prefs.theme = theme
    prefs.default_ticker = cleaned
    prefs.preferred_currency = currency
    if "notify_product" in body:
        prefs.notify_product = bool(body.get("notify_product"))
    prefs.updated_at = utcnow()
    db.session.commit()
    upsert_user(request.user)
    return jsonify({"ok": True, "user": public_user(request.user)})


@account_bp.patch("/account")
@require_user()
def update_account():
    body = request.get_json(silent=True) or {}
    if "role" in body or "is_verified" in body or "is_active" in body:
        return jsonify({"ok": False, "error": "That field cannot be changed here.", "code": "FORBIDDEN"}), 403
    name = validate_name(body.get("full_name", request.user.full_name))
    if not name:
        return jsonify({"ok": False, "error": "Enter your full name."}), 400
    request.user.full_name = name
    request.user.updated_at = utcnow()
    db.session.commit()
    upsert_user(request.user)
    return jsonify({"ok": True, "user": public_user(request.user)})


@account_bp.post("/account/email")
@require_user()
def change_email():
    body = request.get_json(silent=True) or {}
    email = validate_email(body.get("email", ""))
    if not email:
        return jsonify({"ok": False, "error": "Enter a valid email address."}), 400
    if not verify_password(body.get("password", ""), request.user.password_hash):
        return jsonify({"ok": False, "error": "The current password is incorrect."}), 400
    if email == request.user.email:
        return jsonify({"ok": False, "error": "That is already your email."}), 400
    if User.query.filter(User.email == email, User.id != request.user.id).first():
        return jsonify({"ok": False, "error": "An account with that email already exists."}), 409
    request.user.pending_email = email
    raw = _issue_verification(request.user, purpose="email_change", new_email=email)
    db.session.commit()
    subject, text, html = verification_message(request.user.full_name, _frontend(f"/verify-email?token={raw}"))
    send_email(email, subject, text, html)
    return jsonify({"ok": True, "message": "Confirm the new address from the email we sent."})


@account_bp.get("/forecasts")
@require_user()
def list_forecasts():
    ticker = validate_ticker(request.args.get("ticker", "")) if request.args.get("ticker") else None
    query = ForecastRecord.query.filter_by(user_id=request.user.id)
    if ticker:
        query = query.filter_by(ticker=ticker)
    rows = query.order_by(ForecastRecord.created_at.desc()).limit(40).all()
    closes = {}
    items = []
    for row in rows:
        if row.ticker not in closes:
            frame = fetch_stock_data(row.ticker, period="1y")
            closes[row.ticker] = {
                index.strftime("%Y-%m-%d"): float(values["Close"])
                for index, values in frame.iterrows()
                if hasattr(index, "strftime")
            }
        actual = closes[row.ticker].get(row.target_session)
        prior = closes[row.ticker].get(row.as_of)
        settled = actual is not None
        direction_correct = None
        residual = None
        if settled and prior is not None:
            direction_correct = (actual >= prior) == (row.ensemble >= row.current_close)
            residual = round(row.ensemble - actual, 2)
        items.append({
            "id": row.id,
            "ticker": row.ticker,
            "as_of": row.as_of,
            "target_session": row.target_session,
            "current_close": row.current_close,
            "ensemble": row.ensemble,
            "lstm": row.lstm,
            "ridge": row.ridge,
            "xgboost": row.xgboost,
            "arima": row.arima,
            "direction": row.direction,
            "data_source": row.data_source,
            "created_at": row.created_at.isoformat() + "Z",
            "status": "SETTLED" if settled else "PENDING",
            "actual_close": round(actual, 2) if settled else None,
            "residual": residual,
            "direction_correct": direction_correct,
            "record_kind": "stored_forecast",
        })
    return jsonify({
        "ok": True,
        "items": items,
        "note": "Only forecasts saved when you opened a prediction are listed. Pending rows have no settled close yet.",
    })


# ── Saved forecasts (MongoDB) ──────────────────────────────────────────────────

@account_bp.post("/saved-forecasts")
@require_user()
def save_forecast_route():
    """Explicitly save the current forecast to MongoDB for later review."""
    body = request.get_json(silent=True) or {}
    if not body.get("ticker"):
        return jsonify({"ok": False, "error": "ticker is required"}), 400
    if not mongo_available():
        return jsonify({"ok": False, "error": "MongoDB is not configured. Add MONGO_URI to .env to enable saved forecasts.", "code": "MONGO_UNAVAILABLE"}), 503
    doc_id = save_user_forecast(request.user.id, body)
    return jsonify({"ok": True, "id": doc_id}), 201


@account_bp.get("/saved-forecasts")
@require_user()
def list_saved_forecasts():
    """List all forecasts the user explicitly saved."""
    if not mongo_available():
        return jsonify({"ok": True, "items": [], "mongo": False})
    ticker = validate_ticker(request.args.get("ticker", "")) if request.args.get("ticker") else None
    items = get_saved_forecasts(request.user.id, ticker=ticker)
    return jsonify({"ok": True, "items": items, "mongo": True})


@account_bp.delete("/saved-forecasts/<doc_id>")
@require_user()
def delete_saved_forecast_route(doc_id: str):
    """Unsave a single saved forecast."""
    if not mongo_available():
        return jsonify({"ok": False, "error": "MongoDB not configured.", "code": "MONGO_UNAVAILABLE"}), 503
    deleted = delete_saved_forecast(request.user.id, doc_id)
    if not deleted:
        return jsonify({"ok": False, "error": "Saved forecast not found.", "code": "NOT_FOUND"}), 404
    return jsonify({"ok": True})


@account_bp.delete("/saved-forecasts")
@require_user()
def delete_all_saved():
    """Unsave ALL saved forecasts for this user."""
    if not mongo_available():
        return jsonify({"ok": False, "error": "MongoDB not configured.", "code": "MONGO_UNAVAILABLE"}), 503
    count = delete_all_saved_forecasts(request.user.id)
    return jsonify({"ok": True, "deleted": count})


# ── Date-based historical OHLC (calendar widget) ──────────────────────────────

@account_bp.get("/history-at")
def history_at():
    """
    GET /api/history-at?ticker=AAPL&date=2024-11-15
    Returns OHLC + summary for the nearest trading session on or before `date`.
    Used by the calendar picker widget in ForecastView.
    """
    ticker = validate_ticker(request.args.get("ticker", "AAPL")) or "AAPL"
    date_str = (request.args.get("date") or "").strip()
    if not date_str:
        return jsonify({"ok": False, "error": "date parameter required (YYYY-MM-DD)"}), 400
    try:
        import pandas as pd
        target = pd.Timestamp(date_str)
    except Exception:
        return jsonify({"ok": False, "error": "Invalid date format. Use YYYY-MM-DD."}), 400

    df = fetch_stock_data(ticker, period="2y")
    if df.empty:
        return jsonify({"ok": False, "error": f"No data for {ticker}"}), 404

    # Find the nearest trading day <= target
    available = df.index[df.index <= target]
    if available.empty:
        # If target is before our data range, return first available day
        available = df.index[:1]

    nearest = available[-1]
    row = df.loc[nearest]

    # Build 30-day window ending on that date for the mini chart
    window_end_idx = df.index.get_loc(nearest)
    window_start   = max(0, window_end_idx - 59)
    window_df      = df.iloc[window_start : window_end_idx + 1]

    history_window = []
    for dt, r in window_df.iterrows():
        history_window.append({
            "date":   dt.strftime("%b %d"),
            "iso":    dt.strftime("%Y-%m-%d"),
            "open":   round(float(r["Open"]),   2),
            "high":   round(float(r["High"]),   2),
            "low":    round(float(r["Low"]),    2),
            "close":  round(float(r["Close"]),  2),
            "volume": int(r["Volume"]),
        })

    # Find previous day for change calculation
    prev_close = None
    if window_end_idx > 0:
        prev_row   = df.iloc[window_end_idx - 1]
        prev_close = round(float(prev_row["Close"]), 2)

    close  = round(float(row["Close"]),  2)
    open_  = round(float(row["Open"]),   2)
    high   = round(float(row["High"]),   2)
    low    = round(float(row["Low"]),    2)
    volume = int(row["Volume"])
    chg    = round(close - prev_close, 2) if prev_close else 0
    chg_pct= round((chg / prev_close * 100) if prev_close else 0, 2)

    return jsonify({
        "ok":          True,
        "ticker":      ticker,
        "date":        nearest.strftime("%Y-%m-%d"),
        "display_date":nearest.strftime("%d %b %Y"),
        "open":        open_,
        "high":        high,
        "low":         low,
        "close":       close,
        "volume":      volume,
        "prev_close":  prev_close,
        "change":      chg,
        "change_pct":  chg_pct,
        "is_positive": chg >= 0,
        "history_window": history_window,  # candlestick data for the chart
        "earliest_available": df.index[0].strftime("%Y-%m-%d"),
        "latest_available":   df.index[-1].strftime("%Y-%m-%d"),
    })

