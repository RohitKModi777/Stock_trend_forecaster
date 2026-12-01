"""
forecast_log.py — Dual-write: SQLite (via SQLAlchemy) + MongoDB.
Every forecast run is stored in both stores when both are available.
"""

from flask import current_app

from services.models import ForecastRecord, db
from services.security import optional_user


def save_forecast(payload: dict):
    predictions = payload.get("predictions") or {}
    user = optional_user()
    user_id = user.id if user else None

    # ── 1. Write to SQLite (always) ──────────────────────────────
    record = ForecastRecord(
        user_id=user_id,
        ticker=payload.get("ticker", ""),
        as_of=payload.get("as_of") or "",
        target_session=payload.get("target_session") or "",
        current_close=float(payload.get("current_close") or 0),
        ensemble=float(predictions.get("ensemble") or 0),
        lstm=_num(predictions.get("lstm")),
        ridge=_num(predictions.get("ridge")),
        xgboost=_num(predictions.get("xgboost")),
        arima=_num(predictions.get("arima")),
        direction=payload.get("direction"),
        data_source=payload.get("data_source") or "unknown",
    )
    db.session.add(record)
    db.session.commit()

    # ── 2. Write to MongoDB (if configured) ──────────────────────
    try:
        from services.mongo_db import save_forecast_mongo
        save_forecast_mongo(payload, user_id=user_id)
    except Exception as exc:
        current_app.logger.debug("MongoDB forecast write skipped: %s", exc)


def _num(value):
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def save_forecast_quietly(payload: dict):
    try:
        save_forecast(payload)
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Could not store forecast record")
