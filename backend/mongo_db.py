"""
mongo_db.py — MongoDB connection and collection helpers for StockTrend.

Collections:
  users                  — mirror of SQLite users table
  sessions               — mirror of SQLite auth_sessions table
  email_tokens           — mirror of email_verification_tokens
  password_reset_tokens  — mirror of password_reset_tokens
  forecasts              — every forecast run (auto-logged)
  saved_forecasts        — user-explicitly-saved forecasts (can be unsaved)
  watchlist              — per-user watchlist

The module connects once and caches the client.  If MONGO_URI is empty or
the server is unreachable it logs a warning and all helpers return None/[]/False
so the app continues using SQLite transparently.
"""

import logging
import os
from datetime import datetime, timezone
from typing import Optional

log = logging.getLogger(__name__)

_client    = None
_db        = None
_connected = False


def _ensure_indexes(database) -> None:
    """Create indexes idempotently — tolerates pre-existing indexes."""

    def safe_index(collection, keys, **kwargs):
        try:
            collection.create_index(keys, **kwargs)
        except Exception as exc:
            code = getattr(exc, "code", None)
            if code == 85:                       # IndexOptionsConflict
                kwargs.pop("name", None)
                try:
                    collection.create_index(keys, **kwargs)
                except Exception:
                    pass
            else:
                log.debug("Index creation note: %s", exc)

    # Auth collections
    safe_index(database.users,                  [("email",        1)], unique=True, name="u_email")
    safe_index(database.users,                  [("sqlite_id",    1)], unique=True, name="u_sqlite_id")
    safe_index(database.sessions,               [("token_hash",   1)], unique=True, name="s_token")
    safe_index(database.sessions,               [("sqlite_id",    1)],              name="s_sqlite_id")
    safe_index(database.sessions,               [("user_id",      1)],              name="s_user")
    safe_index(database.sessions,               [("expires_at",   1)],              name="s_expires")
    safe_index(database.email_tokens,           [("token_hash",   1)], unique=True, name="et_token")
    safe_index(database.email_tokens,           [("user_id",      1)],              name="et_user")
    safe_index(database.password_reset_tokens,  [("token_hash",   1)], unique=True, name="prt_token")
    safe_index(database.password_reset_tokens,  [("user_id",      1)],              name="prt_user")

    # Feature collections
    safe_index(database.forecasts,              [("user_id",      1), ("created_at", -1)], name="fc_user_time")
    safe_index(database.forecasts,              [("ticker",       1), ("as_of",       1)], name="fc_ticker_date")
    safe_index(database.saved_forecasts,        [("user_id",      1), ("created_at", -1)], name="sf_user_time")
    safe_index(database.saved_forecasts,        [("user_id",      1), ("ticker",      1)], name="sf_user_ticker")
    safe_index(database.watchlist,              [("user_id",      1), ("ticker",      1)], unique=True, name="wl_user_ticker")


def _connect():
    global _client, _db, _connected

    if _connected and _db is not None:
        return _db

    uri = os.environ.get("MONGO_URI", "").strip()
    if not uri:
        return None

    try:
        from pymongo import MongoClient
        from pymongo.server_api import ServerApi

        client = MongoClient(
            uri,
            server_api=ServerApi("1"),
            serverSelectionTimeoutMS=8000,
            connectTimeoutMS=8000,
            socketTimeoutMS=10000,
        )
        client.admin.command("ping")

        db_name  = os.environ.get("MONGO_DB", "stocktrend").strip()
        database = client[db_name]

        # Drop the leftover diagnostic collection if it exists
        if "_connection_test" in database.list_collection_names():
            database.drop_collection("_connection_test")
            log.info("Dropped orphan _connection_test collection")

        _ensure_indexes(database)

        _client    = client
        _db        = database
        _connected = True
        log.info("MongoDB connected -> %s", db_name)
        return _db

    except Exception as exc:
        log.warning("MongoDB unavailable (%s) — using SQLite fallback", exc)
        _client    = None
        _db        = None
        _connected = False
        return None


def get_db():
    return _connect()


def mongo_available() -> bool:
    return _connect() is not None


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ─────────────────────────────────────────────────────────────────────────────
# Auth mirror helpers — keep MongoDB in sync with SQLite auth operations
# ─────────────────────────────────────────────────────────────────────────────

def upsert_user(user) -> None:
    """
    Mirror a SQLAlchemy User object into MongoDB.
    Called after: register, verify-email, login, change-password, update-account.
    """
    database = get_db()
    if database is None:
        return
    try:
        prefs = user.preferences
        doc = {
            "sqlite_id":     user.id,
            "full_name":     user.full_name,
            "email":         user.email,
            "role":          user.role,
            "is_verified":   user.is_verified,
            "is_active":     user.is_active,
            "pending_email": user.pending_email,
            "created_at":    _to_dt(user.created_at),
            "updated_at":    _to_dt(user.updated_at),
            "last_login":    _to_dt(user.last_login),
            "preferences": {
                "theme":               prefs.theme             if prefs else "dark",
                "default_ticker":      prefs.default_ticker    if prefs else "AAPL",
                "preferred_currency":  prefs.preferred_currency if prefs else "USD",
                "notify_product":      prefs.notify_product    if prefs else True,
            } if prefs else {},
        }
        database.users.update_one(
            {"sqlite_id": user.id},
            {"$set": doc},
            upsert=True,
        )
    except Exception as exc:
        log.debug("upsert_user failed: %s", exc)


def upsert_session(session) -> None:
    """Mirror an AuthSession row into MongoDB."""
    database = get_db()
    if database is None:
        return
    try:
        doc = {
            "sqlite_id":  session.id,
            "user_id":    session.user_id,
            "token_hash": session.token_hash,
            "expires_at": _to_dt(session.expires_at),
            "revoked_at": _to_dt(session.revoked_at),
            "remember":   session.remember,
            "created_at": _to_dt(session.created_at),
        }
        database.sessions.update_one(
            {"sqlite_id": session.id},
            {"$set": doc},
            upsert=True,
        )
    except Exception as exc:
        log.debug("upsert_session failed: %s", exc)


def upsert_email_token(token) -> None:
    """Mirror an EmailVerificationToken row into MongoDB."""
    database = get_db()
    if database is None:
        return
    try:
        doc = {
            "user_id":    token.user_id,
            "token_hash": token.token_hash,
            "purpose":    token.purpose,
            "new_email":  token.new_email,
            "expires_at": _to_dt(token.expires_at),
            "used_at":    _to_dt(token.used_at),
            "created_at": _to_dt(token.created_at),
        }
        database.email_tokens.update_one(
            {"token_hash": token.token_hash},
            {"$set": doc},
            upsert=True,
        )
    except Exception as exc:
        log.debug("upsert_email_token failed: %s", exc)


def upsert_reset_token(token) -> None:
    """Mirror a PasswordResetToken row into MongoDB."""
    database = get_db()
    if database is None:
        return
    try:
        doc = {
            "user_id":    token.user_id,
            "token_hash": token.token_hash,
            "expires_at": _to_dt(token.expires_at),
            "used_at":    _to_dt(token.used_at),
            "created_at": _to_dt(token.created_at),
        }
        database.password_reset_tokens.update_one(
            {"token_hash": token.token_hash},
            {"$set": doc},
            upsert=True,
        )
    except Exception as exc:
        log.debug("upsert_reset_token failed: %s", exc)


def sync_all_sqlite_users() -> int:
    """
    One-time sync: copy every existing SQLite user into MongoDB.
    Called once at app startup so historical users appear in Mongo immediately.
    """
    database = get_db()
    if database is None:
        return 0
    try:
        from models import User
        users = User.query.all()
        count = 0
        for u in users:
            upsert_user(u)
            count += 1
        log.info("sync_all_sqlite_users: synced %d users to MongoDB", count)
        return count
    except Exception as exc:
        log.warning("sync_all_sqlite_users failed: %s", exc)
        return 0


# ─────────────────────────────────────────────────────────────────────────────
# Forecast record helpers
# ─────────────────────────────────────────────────────────────────────────────

def save_forecast_mongo(payload: dict, user_id: Optional[int] = None) -> Optional[str]:
    database = get_db()
    if database is None:
        return None
    predictions = payload.get("predictions") or {}
    doc = {
        "user_id":            user_id,
        "ticker":             payload.get("ticker", ""),
        "as_of":              payload.get("as_of") or "",
        "target_session":     payload.get("target_session") or "",
        "current_close":      float(payload.get("current_close") or 0),
        "ensemble":           float(predictions.get("ensemble") or 0),
        "lstm":               _num(predictions.get("lstm")),
        "arima":              _num(predictions.get("arima")),
        "direction":          payload.get("direction"),
        "confidence":         _num(payload.get("confidence_score")),
        "corridor_1sigma":    payload.get("corridor_1sigma"),
        "corridor_2sigma":    payload.get("corridor_2sigma"),
        "multi_day_forecast": payload.get("multi_day_forecast") or [],
        "data_source":        payload.get("data_source") or "unknown",
        "days":               int(payload.get("days") or 1),
        "created_at":         utcnow(),
    }
    result = database.forecasts.insert_one(doc)
    return str(result.inserted_id)


def get_forecasts_mongo(user_id: int, ticker: Optional[str] = None, limit: int = 40) -> list:
    database = get_db()
    if database is None:
        return []
    filt = {"user_id": user_id}
    if ticker:
        filt["ticker"] = ticker
    cursor = database.forecasts.find(filt).sort("created_at", -1).limit(limit)
    return [_serialize(doc) for doc in cursor]


# ─────────────────────────────────────────────────────────────────────────────
# Saved forecasts
# ─────────────────────────────────────────────────────────────────────────────

def save_user_forecast(user_id: int, payload: dict) -> Optional[str]:
    database = get_db()
    if database is None:
        return None
    predictions = payload.get("predictions") or {}
    doc = {
        "user_id":            user_id,
        "ticker":             payload.get("ticker", ""),
        "as_of":              payload.get("as_of") or "",
        "target_session":     payload.get("target_session") or "",
        "current_close":      float(payload.get("current_close") or 0),
        "ensemble":           float(predictions.get("ensemble") or 0),
        "direction":          payload.get("direction"),
        "confidence":         _num(payload.get("confidence_score")),
        "corridor_1sigma":    payload.get("corridor_1sigma"),
        "corridor_2sigma":    payload.get("corridor_2sigma"),
        "multi_day_forecast": payload.get("multi_day_forecast") or [],
        "days":               int(payload.get("days") or 1),
        "data_source":        payload.get("data_source") or "unknown",
        "note":               payload.get("note") or "",
        "created_at":         utcnow(),
    }
    result = database.saved_forecasts.insert_one(doc)
    return str(result.inserted_id)


def get_saved_forecasts(user_id: int, ticker: Optional[str] = None) -> list:
    database = get_db()
    if database is None:
        return []
    filt = {"user_id": user_id}
    if ticker:
        filt["ticker"] = ticker
    cursor = database.saved_forecasts.find(filt).sort("created_at", -1)
    return [_serialize(doc) for doc in cursor]


def delete_saved_forecast(user_id: int, doc_id: str) -> bool:
    database = get_db()
    if database is None:
        return False
    from bson import ObjectId
    try:
        oid = ObjectId(doc_id)
    except Exception:
        return False
    result = database.saved_forecasts.delete_one({"_id": oid, "user_id": user_id})
    return result.deleted_count == 1


def delete_all_saved_forecasts(user_id: int) -> int:
    database = get_db()
    if database is None:
        return 0
    result = database.saved_forecasts.delete_many({"user_id": user_id})
    return result.deleted_count


# ─────────────────────────────────────────────────────────────────────────────
# Watchlist helpers
# ─────────────────────────────────────────────────────────────────────────────

def add_watchlist_mongo(user_id: int, ticker: str) -> Optional[str]:
    database = get_db()
    if database is None:
        return None
    from pymongo.errors import DuplicateKeyError
    doc = {"user_id": user_id, "ticker": ticker, "created_at": utcnow()}
    try:
        result = database.watchlist.insert_one(doc)
        return str(result.inserted_id)
    except DuplicateKeyError:
        existing = database.watchlist.find_one({"user_id": user_id, "ticker": ticker})
        return str(existing["_id"]) if existing else None


def remove_watchlist_mongo(user_id: int, doc_id: str) -> bool:
    database = get_db()
    if database is None:
        return False
    from bson import ObjectId
    try:
        oid = ObjectId(doc_id)
    except Exception:
        return False
    result = database.watchlist.delete_one({"_id": oid, "user_id": user_id})
    return result.deleted_count == 1


def list_watchlist_mongo(user_id: int) -> list:
    database = get_db()
    if database is None:
        return []
    cursor = database.watchlist.find({"user_id": user_id}).sort("created_at", -1)
    return [_serialize(doc) for doc in cursor]


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

def _num(v):
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _to_dt(v) -> Optional[datetime]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    return None


def _serialize(doc: dict) -> dict:
    out = {}
    for k, v in doc.items():
        if k == "_id":
            out["id"] = str(v)
        elif hasattr(v, "isoformat"):
            out[k] = v.isoformat() + "Z"
        elif isinstance(v, list):
            out[k] = [_serialize(i) if isinstance(i, dict) else i for i in v]
        else:
            out[k] = v
    return out


Collections:
  forecasts            — every forecast run (auto-logged)
  saved_forecasts      — user-explicitly-saved forecasts (can be unsaved)
  watchlist            — per-user watchlist (mirrors SQLite WatchlistItem)
  users / sessions / email_tokens / password_reset_tokens — auth layer

The module connects once and caches the client.  If MONGO_URI is empty or
the server is unreachable it logs a warning and all helpers return None/[]/False
so the app continues using SQLite transparently.
"""

import logging
import os
from datetime import datetime, timezone
from typing import Optional

log = logging.getLogger(__name__)

_client = None
_db     = None
_connected = False          # True only after a successful ping


def _ensure_indexes(database) -> None:
    """
    Create indexes idempotently.
    pymongo raises IndexOptionsConflict (code 85) if you try to create
    an index on the same keys but with a different name than what already
    exists.  We handle that by catching code-85 and re-trying without a
    custom name, which makes MongoDB keep whatever name is already there.
    """

    def safe_index(collection, keys, **kwargs):
        try:
            collection.create_index(keys, **kwargs)
        except Exception as exc:
            code = getattr(exc, "code", None)
            if code == 85:                       # IndexOptionsConflict — index already exists
                # Retry without the name so we accept whatever name MongoDB already has
                kwargs.pop("name", None)
                try:
                    collection.create_index(keys, **kwargs)
                except Exception:
                    pass                         # already there — that's fine
            else:
                log.debug("Index creation skipped: %s", exc)

    safe_index(database.forecasts,       [("user_id", 1), ("created_at", -1)], name="fc_user_time")
    safe_index(database.forecasts,       [("ticker",  1), ("as_of",      1)],  name="fc_ticker_date")
    safe_index(database.saved_forecasts, [("user_id", 1), ("created_at", -1)], name="sf_user_time")
    safe_index(database.saved_forecasts, [("user_id", 1), ("ticker",     1)],  name="sf_user_ticker")
    safe_index(database.watchlist,       [("user_id", 1), ("ticker",     1)],  unique=True, name="wl_user_ticker")
    safe_index(database.users,           [("email",   1)],                     unique=True, name="u_email")
    safe_index(database.sessions,        [("token_hash", 1)],                  unique=True, name="s_token")
    safe_index(database.sessions,        [("expires_at", 1)],                              name="s_expires")
    safe_index(database.email_tokens,    [("token_hash", 1)],                  unique=True, name="et_token")
    safe_index(database.password_reset_tokens, [("token_hash", 1)],            unique=True, name="prt_token")


def _connect():
    global _client, _db, _connected

    # Already successfully connected
    if _connected and _db is not None:
        return _db

    uri = os.environ.get("MONGO_URI", "").strip()
    if not uri:
        return None

    try:
        from pymongo import MongoClient
        from pymongo.server_api import ServerApi

        client = MongoClient(
            uri,
            server_api=ServerApi("1"),
            serverSelectionTimeoutMS=8000,
            connectTimeoutMS=8000,
            socketTimeoutMS=10000,
        )
        # Ping verifies credentials + network in one call
        client.admin.command("ping")

        db_name = os.environ.get("MONGO_DB", "stocktrend").strip()
        database = client[db_name]

        # Create indexes — idempotent, tolerates pre-existing names
        _ensure_indexes(database)

        _client    = client
        _db        = database
        _connected = True
        log.info("MongoDB connected → %s", db_name)
        return _db

    except Exception as exc:
        log.warning("MongoDB unavailable (%s) — using SQLite fallback", exc)
        # Reset so a later call can retry (e.g. if the network was temporarily down)
        _client    = None
        _db        = None
        _connected = False
        return None


def get_db():
    """Return the connected database, or None if MongoDB is not available."""
    return _connect()


def mongo_available() -> bool:
    """True when MongoDB is reachable and fully initialised."""
    return _connect() is not None


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ─────────────────────────────────────────────────────────────────────────────
# Forecast record helpers (auto-logged on every /predict call)
# ─────────────────────────────────────────────────────────────────────────────

def save_forecast_mongo(payload: dict, user_id: Optional[int] = None) -> Optional[str]:
    """
    Persist a forecast run document.  Returns the inserted _id as a string,
    or None when MongoDB is not available.
    """
    database = get_db()
    if database is None:
        return None

    predictions = payload.get("predictions") or {}
    doc = {
        "user_id":            user_id,
        "ticker":             payload.get("ticker", ""),
        "as_of":              payload.get("as_of") or "",
        "target_session":     payload.get("target_session") or "",
        "current_close":      float(payload.get("current_close") or 0),
        "ensemble":           float(predictions.get("ensemble") or 0),
        "lstm":               _num(predictions.get("lstm")),
        "arima":              _num(predictions.get("arima")),
        "direction":          payload.get("direction"),
        "confidence":         _num(payload.get("confidence_score")),
        "corridor_1sigma":    payload.get("corridor_1sigma"),
        "corridor_2sigma":    payload.get("corridor_2sigma"),
        "multi_day_forecast": payload.get("multi_day_forecast") or [],
        "data_source":        payload.get("data_source") or "unknown",
        "days":               int(payload.get("days") or 1),
        "created_at":         utcnow(),
    }
    result = database.forecasts.insert_one(doc)
    return str(result.inserted_id)


def get_forecasts_mongo(user_id: int, ticker: Optional[str] = None, limit: int = 40) -> list:
    database = get_db()
    if database is None:
        return []
    filt = {"user_id": user_id}
    if ticker:
        filt["ticker"] = ticker
    cursor = database.forecasts.find(filt).sort("created_at", -1).limit(limit)
    return [_serialize(doc) for doc in cursor]


# ─────────────────────────────────────────────────────────────────────────────
# Saved forecasts (user-explicitly saved, can be individually unsaved)
# ─────────────────────────────────────────────────────────────────────────────

def save_user_forecast(user_id: int, payload: dict) -> Optional[str]:
    """Explicitly save a forecast the user wants to keep."""
    database = get_db()
    if database is None:
        return None

    predictions = payload.get("predictions") or {}
    doc = {
        "user_id":            user_id,
        "ticker":             payload.get("ticker", ""),
        "as_of":              payload.get("as_of") or "",
        "target_session":     payload.get("target_session") or "",
        "current_close":      float(payload.get("current_close") or 0),
        "ensemble":           float(predictions.get("ensemble") or 0),
        "direction":          payload.get("direction"),
        "confidence":         _num(payload.get("confidence_score")),
        "corridor_1sigma":    payload.get("corridor_1sigma"),
        "corridor_2sigma":    payload.get("corridor_2sigma"),
        "multi_day_forecast": payload.get("multi_day_forecast") or [],
        "days":               int(payload.get("days") or 1),
        "data_source":        payload.get("data_source") or "unknown",
        "note":               payload.get("note") or "",
        "created_at":         utcnow(),
    }
    result = database.saved_forecasts.insert_one(doc)
    return str(result.inserted_id)


def get_saved_forecasts(user_id: int, ticker: Optional[str] = None) -> list:
    database = get_db()
    if database is None:
        return []
    filt = {"user_id": user_id}
    if ticker:
        filt["ticker"] = ticker
    cursor = database.saved_forecasts.find(filt).sort("created_at", -1)
    return [_serialize(doc) for doc in cursor]


def delete_saved_forecast(user_id: int, doc_id: str) -> bool:
    """Remove a single saved forecast. Returns True if deleted."""
    database = get_db()
    if database is None:
        return False
    from bson import ObjectId
    try:
        oid = ObjectId(doc_id)
    except Exception:
        return False
    result = database.saved_forecasts.delete_one({"_id": oid, "user_id": user_id})
    return result.deleted_count == 1


def delete_all_saved_forecasts(user_id: int) -> int:
    """Delete ALL saved forecasts for a user. Returns count deleted."""
    database = get_db()
    if database is None:
        return 0
    result = database.saved_forecasts.delete_many({"user_id": user_id})
    return result.deleted_count


# ─────────────────────────────────────────────────────────────────────────────
# Watchlist helpers
# ─────────────────────────────────────────────────────────────────────────────

def add_watchlist_mongo(user_id: int, ticker: str) -> Optional[str]:
    database = get_db()
    if database is None:
        return None
    from pymongo.errors import DuplicateKeyError
    doc = {"user_id": user_id, "ticker": ticker, "created_at": utcnow()}
    try:
        result = database.watchlist.insert_one(doc)
        return str(result.inserted_id)
    except DuplicateKeyError:
        existing = database.watchlist.find_one({"user_id": user_id, "ticker": ticker})
        return str(existing["_id"]) if existing else None


def remove_watchlist_mongo(user_id: int, doc_id: str) -> bool:
    database = get_db()
    if database is None:
        return False
    from bson import ObjectId
    try:
        oid = ObjectId(doc_id)
    except Exception:
        return False
    result = database.watchlist.delete_one({"_id": oid, "user_id": user_id})
    return result.deleted_count == 1


def list_watchlist_mongo(user_id: int) -> list:
    database = get_db()
    if database is None:
        return []
    cursor = database.watchlist.find({"user_id": user_id}).sort("created_at", -1)
    return [_serialize(doc) for doc in cursor]


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

def _num(v):
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _serialize(doc: dict) -> dict:
    """Convert ObjectId → str, datetime → ISO-8601 string."""
    out = {}
    for k, v in doc.items():
        if k == "_id":
            out["id"] = str(v)
        elif hasattr(v, "isoformat"):
            out[k] = v.isoformat() + "Z"
        elif isinstance(v, list):
            out[k] = [_serialize(item) if isinstance(item, dict) else item for item in v]
        else:
            out[k] = v
    return out
