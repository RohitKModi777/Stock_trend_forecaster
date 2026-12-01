"""
forecast_log.py — Persists every forecast run to the configured store (MongoDB primary).
"""

from flask import current_app

from services.models import db
from services.security import optional_user
from services.store import save_forecast_record


def save_forecast(payload: dict):
    user = optional_user()
    save_forecast_record(payload, user_id=user.id if user else None)


def save_forecast_quietly(payload: dict):
    try:
        save_forecast(payload)
    except Exception:
        try:
            db.session.rollback()
        except Exception:
            pass
        current_app.logger.exception("Could not store forecast record")
