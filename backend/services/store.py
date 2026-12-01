"""
store.py — Unified persistence layer for StockTrend.

Uses MongoDB (`MONGO_URI`) as the primary database for all users, sessions,
tokens, watchlists, preferences, and forecast records.
Falls back to SQLAlchemy only when `MONGO_URI` is unset (e.g. offline pytest).
"""

from datetime import datetime, timezone
from types import SimpleNamespace

from flask import current_app

from services.models import (
    AuthSession,
    EmailVerificationToken,
    ForecastRecord,
    PasswordResetToken,
    User,
    UserPreference,
    WatchlistItem,
    db,
    utcnow,
)
from services.mongo_db import get_db


def _using_mongo() -> bool:
    return bool(current_app.config.get("MONGO_URI")) and get_db() is not None


def _naive_utc(dt):
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _oid(value):
    from bson import ObjectId

    try:
        return ObjectId(str(value))
    except Exception:
        return None


def _wrap_user(doc: dict | None):
    if not doc:
        return None
    prefs_doc = doc.get("preferences") or {}
    prefs = SimpleNamespace(
        theme=prefs_doc.get("theme", "dark"),
        default_ticker=prefs_doc.get("default_ticker", "AAPL"),
        preferred_currency=prefs_doc.get("preferred_currency", "USD"),
        notify_product=bool(prefs_doc.get("notify_product", True)),
        updated_at=_naive_utc(prefs_doc.get("updated_at")),
    )
    return SimpleNamespace(
        id=str(doc["_id"]),
        full_name=doc.get("full_name", ""),
        email=doc.get("email", ""),
        password_hash=doc.get("password_hash", ""),
        role=doc.get("role", "USER"),
        is_verified=bool(doc.get("is_verified", False)),
        is_active=bool(doc.get("is_active", True)),
        pending_email=doc.get("pending_email"),
        created_at=_naive_utc(doc.get("created_at")),
        updated_at=_naive_utc(doc.get("updated_at")),
        last_login=_naive_utc(doc.get("last_login")),
        preferences=prefs,
    )


def _wrap_session(doc: dict | None):
    if not doc:
        return None
    return SimpleNamespace(
        id=str(doc["_id"]),
        user_id=str(doc.get("user_id", "")),
        token_hash=doc.get("token_hash", ""),
        expires_at=_naive_utc(doc.get("expires_at")),
        revoked_at=_naive_utc(doc.get("revoked_at")),
        remember=bool(doc.get("remember", False)),
        created_at=_naive_utc(doc.get("created_at")),
    )


def _wrap_token(doc: dict | None):
    if not doc:
        return None
    return SimpleNamespace(
        id=str(doc["_id"]),
        user_id=str(doc.get("user_id", "")),
        token_hash=doc.get("token_hash", ""),
        purpose=doc.get("purpose", "verify"),
        new_email=doc.get("new_email"),
        expires_at=_naive_utc(doc.get("expires_at")),
        used_at=_naive_utc(doc.get("used_at")),
        created_at=_naive_utc(doc.get("created_at")),
    )


def _wrap_watchlist(doc: dict):
    return SimpleNamespace(
        id=str(doc["_id"]),
        user_id=str(doc.get("user_id", "")),
        ticker=doc.get("ticker", ""),
        created_at=_naive_utc(doc.get("created_at")),
    )


def _wrap_forecast(doc: dict):
    return SimpleNamespace(
        id=str(doc["_id"]),
        user_id=str(doc["user_id"]) if doc.get("user_id") is not None else None,
        ticker=doc.get("ticker", ""),
        as_of=doc.get("as_of", ""),
        target_session=doc.get("target_session", ""),
        current_close=float(doc.get("current_close") or 0),
        ensemble=float(doc.get("ensemble") or 0),
        lstm=doc.get("lstm"),
        ridge=doc.get("ridge"),
        xgboost=doc.get("xgboost"),
        arima=doc.get("arima"),
        direction=doc.get("direction"),
        data_source=doc.get("data_source", "unknown"),
        created_at=_naive_utc(doc.get("created_at")),
    )


# ── Users ─────────────────────────────────────────────────────────────────────

def find_user_by_email(email: str):
    if not email:
        return None
    if _using_mongo():
        mdb = get_db()
        return _wrap_user(mdb.users.find_one({"email": email}))
    return User.query.filter_by(email=email).first()


def find_user_by_id(user_id):
    if user_id is None:
        return None
    if _using_mongo():
        mdb = get_db()
        oid = _oid(user_id)
        if oid is None:
            return None
        return _wrap_user(mdb.users.find_one({"_id": oid}))
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


def find_user_by_email_excluding(email: str, exclude_user_id):
    if _using_mongo():
        mdb = get_db()
        oid = _oid(exclude_user_id)
        query = {"email": email}
        if oid is not None:
            query["_id"] = {"$ne": oid}
        return _wrap_user(mdb.users.find_one(query))
    return User.query.filter(User.email == email, User.id != int(exclude_user_id)).first()


def create_user(
    full_name: str,
    email: str,
    password_hash: str,
    role: str = "USER",
    is_verified: bool = False,
    is_active: bool = True,
):
    now = utcnow()
    if _using_mongo():
        mdb = get_db()
        doc = {
            "full_name": full_name,
            "email": email,
            "password_hash": password_hash,
            "role": role,
            "is_verified": bool(is_verified),
            "is_active": bool(is_active),
            "pending_email": None,
            "created_at": now,
            "updated_at": now,
            "last_login": None,
            "preferences": {
                "theme": "dark",
                "default_ticker": "AAPL",
                "preferred_currency": "USD",
                "notify_product": True,
                "updated_at": now,
            },
        }
        res = mdb.users.insert_one(doc)
        doc["_id"] = res.inserted_id
        return _wrap_user(doc)

    user = User(
        full_name=full_name,
        email=email,
        password_hash=password_hash,
        role=role,
        is_verified=is_verified,
        is_active=is_active,
    )
    db.session.add(user)
    db.session.flush()
    db.session.add(UserPreference(user_id=user.id))
    db.session.commit()
    return user


def update_user(user_id, fields: dict | None = None, prefs_fields: dict | None = None):
    now = utcnow()
    if _using_mongo():
        mdb = get_db()
        oid = _oid(user_id)
        if oid is None:
            return None
        updates = {"updated_at": now}
        if fields:
            updates.update(fields)
        if prefs_fields:
            for k, v in prefs_fields.items():
                updates[f"preferences.{k}"] = v
            updates["preferences.updated_at"] = now
        mdb.users.update_one({"_id": oid}, {"$set": updates})
        return _wrap_user(mdb.users.find_one({"_id": oid}))

    user = db.session.get(User, int(user_id))
    if user is None:
        return None
    if fields:
        for k, v in fields.items():
            setattr(user, k, v)
    user.updated_at = now
    if prefs_fields:
        if user.preferences is None:
            user.preferences = UserPreference(user_id=user.id)
            db.session.add(user.preferences)
        for k, v in prefs_fields.items():
            setattr(user.preferences, k, v)
        user.preferences.updated_at = now
    db.session.commit()
    return user


def list_users(query: str = "", limit: int = 200) -> list:
    if _using_mongo():
        mdb = get_db()
        docs = list(mdb.users.find({}).sort("created_at", -1).limit(limit))
        rows = [_wrap_user(d) for d in docs]
    else:
        rows = User.query.order_by(User.created_at.desc()).limit(limit).all()
    if query:
        q = query.lower()
        rows = [r for r in rows if q in r.email.lower() or q in r.full_name.lower()]
    return rows


def user_stats() -> dict:
    if _using_mongo():
        mdb = get_db()
        total = mdb.users.count_documents({})
        verified = mdb.users.count_documents({"is_verified": True})
        active = mdb.users.count_documents({"is_active": True})
        admins = mdb.users.count_documents({"role": "ADMIN"})
    else:
        users = User.query
        total = users.count()
        verified = users.filter_by(is_verified=True).count()
        active = users.filter_by(is_active=True).count()
        admins = users.filter_by(role="ADMIN").count()
    return {
        "total_users": total,
        "verified_users": verified,
        "unverified_users": total - verified,
        "active_users": active,
        "inactive_users": total - active,
        "admins": admins,
    }


def count_active_admins() -> int:
    if _using_mongo():
        return get_db().users.count_documents({"role": "ADMIN", "is_active": True})
    return User.query.filter_by(role="ADMIN", is_active=True).count()


# ── Sessions ──────────────────────────────────────────────────────────────────

def create_session(user_id, token_hash: str, expires_at: datetime, remember: bool):
    now = utcnow()
    if _using_mongo():
        mdb = get_db()
        doc = {
            "user_id": str(user_id),
            "token_hash": token_hash,
            "expires_at": expires_at,
            "revoked_at": None,
            "remember": bool(remember),
            "created_at": now,
        }
        res = mdb.sessions.insert_one(doc)
        doc["_id"] = res.inserted_id
        return _wrap_session(doc)

    row = AuthSession(
        user_id=int(user_id),
        token_hash=token_hash,
        expires_at=expires_at,
        remember=remember,
    )
    db.session.add(row)
    db.session.commit()
    return row


def find_active_session(token_hash: str):
    if _using_mongo():
        mdb = get_db()
        return _wrap_session(mdb.sessions.find_one({"token_hash": token_hash, "revoked_at": None}))
    return AuthSession.query.filter_by(token_hash=token_hash, revoked_at=None).first()


def revoke_session(session_id):
    now = utcnow()
    if _using_mongo():
        oid = _oid(session_id)
        if oid is not None:
            get_db().sessions.update_one({"_id": oid}, {"$set": {"revoked_at": now}})
        return
    row = db.session.get(AuthSession, int(session_id))
    if row is not None:
        row.revoked_at = now
        db.session.commit()


def extend_session(session_id, new_expires_at: datetime):
    if _using_mongo():
        oid = _oid(session_id)
        if oid is not None:
            get_db().sessions.update_one({"_id": oid}, {"$set": {"expires_at": new_expires_at}})
        return
    row = db.session.get(AuthSession, int(session_id))
    if row is not None:
        row.expires_at = new_expires_at
        db.session.commit()


def revoke_all_user_sessions(user_id, except_session_id=None):
    now = utcnow()
    if _using_mongo():
        filt = {"user_id": str(user_id), "revoked_at": None}
        if except_session_id is not None:
            oid = _oid(except_session_id)
            if oid is not None:
                filt["_id"] = {"$ne": oid}
        get_db().sessions.update_many(filt, {"$set": {"revoked_at": now}})
        return

    query = AuthSession.query.filter_by(user_id=int(user_id), revoked_at=None)
    if except_session_id is not None:
        query = query.filter(AuthSession.id != int(except_session_id))
    for session in query.all():
        session.revoked_at = now
    db.session.commit()


# ── Verification & Reset Tokens ──────────────────────────────────────────────

def issue_email_token(
    user_id,
    token_hash: str,
    purpose: str = "verify",
    new_email: str | None = None,
    expires_at: datetime | None = None,
):
    now = utcnow()
    if _using_mongo():
        mdb = get_db()
        uid = str(user_id)
        mdb.email_tokens.update_many(
            {"user_id": uid, "purpose": purpose, "used_at": None},
            {"$set": {"used_at": now}},
        )
        doc = {
            "user_id": uid,
            "token_hash": token_hash,
            "purpose": purpose,
            "new_email": new_email,
            "expires_at": expires_at,
            "used_at": None,
            "created_at": now,
        }
        res = mdb.email_tokens.insert_one(doc)
        doc["_id"] = res.inserted_id
        return _wrap_token(doc)

    EmailVerificationToken.query.filter_by(user_id=int(user_id), purpose=purpose, used_at=None).update(
        {"used_at": now}
    )
    row = EmailVerificationToken(
        user_id=int(user_id),
        token_hash=token_hash,
        purpose=purpose,
        new_email=new_email,
        expires_at=expires_at,
    )
    db.session.add(row)
    db.session.commit()
    return row


def find_email_token(token_hash: str):
    if _using_mongo():
        return _wrap_token(get_db().email_tokens.find_one({"token_hash": token_hash}))
    return EmailVerificationToken.query.filter_by(token_hash=token_hash).first()


def mark_email_token_used(token_id):
    now = utcnow()
    if _using_mongo():
        oid = _oid(token_id)
        if oid is not None:
            get_db().email_tokens.update_one({"_id": oid}, {"$set": {"used_at": now}})
        return
    row = db.session.get(EmailVerificationToken, int(token_id))
    if row is not None:
        row.used_at = now
        db.session.commit()


def issue_reset_token(user_id, token_hash: str, expires_at: datetime):
    now = utcnow()
    if _using_mongo():
        mdb = get_db()
        uid = str(user_id)
        mdb.password_reset_tokens.update_many(
            {"user_id": uid, "used_at": None},
            {"$set": {"used_at": now}},
        )
        doc = {
            "user_id": uid,
            "token_hash": token_hash,
            "expires_at": expires_at,
            "used_at": None,
            "created_at": now,
        }
        res = mdb.password_reset_tokens.insert_one(doc)
        doc["_id"] = res.inserted_id
        return _wrap_token(doc)

    PasswordResetToken.query.filter_by(user_id=int(user_id), used_at=None).update({"used_at": now})
    row = PasswordResetToken(
        user_id=int(user_id),
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.session.add(row)
    db.session.commit()
    return row


def find_reset_token(token_hash: str):
    if _using_mongo():
        return _wrap_token(get_db().password_reset_tokens.find_one({"token_hash": token_hash}))
    return PasswordResetToken.query.filter_by(token_hash=token_hash).first()


def mark_reset_token_used(token_id):
    now = utcnow()
    if _using_mongo():
        oid = _oid(token_id)
        if oid is not None:
            get_db().password_reset_tokens.update_one({"_id": oid}, {"$set": {"used_at": now}})
        return
    row = db.session.get(PasswordResetToken, int(token_id))
    if row is not None:
        row.used_at = now
        db.session.commit()


# ── Watchlist ─────────────────────────────────────────────────────────────────

def list_watchlist(user_id) -> list:
    if _using_mongo():
        docs = list(get_db().watchlist.find({"user_id": str(user_id)}).sort("created_at", -1))
        return [_wrap_watchlist(d) for d in docs]
    return WatchlistItem.query.filter_by(user_id=int(user_id)).order_by(WatchlistItem.created_at.desc()).all()


def add_watchlist(user_id, ticker: str) -> tuple:
    now = utcnow()
    if _using_mongo():
        mdb = get_db()
        uid = str(user_id)
        existing = mdb.watchlist.find_one({"user_id": uid, "ticker": ticker})
        if existing:
            return _wrap_watchlist(existing), False
        doc = {"user_id": uid, "ticker": ticker, "created_at": now}
        res = mdb.watchlist.insert_one(doc)
        doc["_id"] = res.inserted_id
        return _wrap_watchlist(doc), True

    existing = WatchlistItem.query.filter_by(user_id=int(user_id), ticker=ticker).first()
    if existing:
        return existing, False
    row = WatchlistItem(user_id=int(user_id), ticker=ticker)
    db.session.add(row)
    db.session.commit()
    return row, True


def delete_watchlist(user_id, item_id) -> bool:
    if _using_mongo():
        oid = _oid(item_id)
        if oid is None:
            return False
        res = get_db().watchlist.delete_one({"_id": oid, "user_id": str(user_id)})
        return res.deleted_count == 1
    try:
        iid = int(item_id)
    except (TypeError, ValueError):
        return False
    row = db.session.get(WatchlistItem, iid)
    if row is None or row.user_id != int(user_id):
        return False
    db.session.delete(row)
    db.session.commit()
    return True


# ── Forecasts ─────────────────────────────────────────────────────────────────

def save_forecast_record(payload: dict, user_id=None):
    predictions = payload.get("predictions") or {}
    now = utcnow()
    if _using_mongo():
        mdb = get_db()
        doc = {
            "user_id": str(user_id) if user_id is not None else None,
            "ticker": payload.get("ticker", ""),
            "as_of": payload.get("as_of") or "",
            "target_session": payload.get("target_session") or "",
            "current_close": float(payload.get("current_close") or 0),
            "ensemble": float(predictions.get("ensemble") or 0),
            "timesfm": _num(predictions.get("timesfm")),
            "lstm": _num(predictions.get("lstm")),
            "ridge": _num(predictions.get("ridge")),
            "xgboost": _num(predictions.get("xgboost")),
            "arima": _num(predictions.get("arima")),
            "direction": payload.get("direction"),
            "confidence": _num(payload.get("confidence_score")),
            "corridor_1sigma": payload.get("corridor_1sigma"),
            "corridor_2sigma": payload.get("corridor_2sigma"),
            "multi_day_forecast": payload.get("multi_day_forecast") or [],
            "data_source": payload.get("data_source") or "unknown",
            "days": int(payload.get("days") or 1),
            "created_at": now,
        }
        mdb.forecasts.insert_one(doc)
        return

    record = ForecastRecord(
        user_id=int(user_id) if user_id is not None else None,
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


def list_forecast_records(user_id, ticker: str | None = None, limit: int = 40) -> list:
    if _using_mongo():
        filt = {"user_id": str(user_id)}
        if ticker:
            filt["ticker"] = ticker
        docs = list(get_db().forecasts.find(filt).sort("created_at", -1).limit(limit))
        return [_wrap_forecast(d) for d in docs]

    query = ForecastRecord.query.filter_by(user_id=int(user_id))
    if ticker:
        query = query.filter_by(ticker=ticker)
    return query.order_by(ForecastRecord.created_at.desc()).limit(limit).all()


def _num(value):
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
