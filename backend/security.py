import hashlib
import hmac
import re
import secrets
import time
from datetime import timedelta
from functools import wraps

from flask import current_app, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db
from models import AuthSession, User, utcnow

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TICKER_RE = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,19}$")
SESSION_COOKIE = "st_session"
CSRF_COOKIE = "st_csrf"


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="scrypt")


def verify_password(password: str, password_hash: str) -> bool:
    return check_password_hash(password_hash, password)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def validate_email(email: str) -> str | None:
    cleaned = (email or "").strip().lower()
    if not EMAIL_RE.match(cleaned) or len(cleaned) > 255:
        return None
    return cleaned


def validate_password(password: str) -> str | None:
    if not isinstance(password, str) or len(password) < 10 or len(password) > 128:
        return "Use 10 to 128 characters."
    if not re.search(r"[a-z]", password) or not re.search(r"[A-Z]", password) or not re.search(r"\d", password):
        return "Include an upper-case letter, a lower-case letter, and a number."
    if password.lower() in {"password123", "changeme123", "stocktrend1"}:
        return "Choose a less common password."
    return None


def validate_name(name: str) -> str | None:
    cleaned = " ".join((name or "").split())
    if len(cleaned) < 2 or len(cleaned) > 80:
        return None
    return cleaned


def validate_ticker(ticker: str) -> str | None:
    cleaned = (ticker or "").strip().upper()
    if not TICKER_RE.match(cleaned):
        return None
    return cleaned


def public_user(user: User) -> dict:
    prefs = user.preferences
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "is_verified": user.is_verified,
        "is_active": user.is_active,
        "pending_email": user.pending_email,
        "created_at": user.created_at.isoformat() + "Z" if user.created_at else None,
        "last_login": user.last_login.isoformat() + "Z" if user.last_login else None,
        "preferences": {
            "theme": prefs.theme if prefs else "dark",
            "default_ticker": prefs.default_ticker if prefs else "AAPL",
            "preferred_currency": prefs.preferred_currency if prefs else "USD",
            "notify_product": bool(prefs.notify_product) if prefs else True,
        },
    }


def cookie_flags() -> dict:
    return {
        "secure": bool(current_app.config.get("COOKIE_SECURE")),
        "samesite": "Lax",
        "path": "/",
    }


def set_csrf_cookie(response, token: str | None = None):
    token = token or new_token()
    response.set_cookie(CSRF_COOKIE, token, httponly=False, max_age=60 * 60 * 12, **cookie_flags())
    return token


def set_session_cookie(response, raw_token: str, max_age: int):
    response.set_cookie(SESSION_COOKIE, raw_token, httponly=True, max_age=max_age, **cookie_flags())


def clear_session_cookie(response):
    response.delete_cookie(SESSION_COOKIE, path="/")


def csrf_ok() -> bool:
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return True
    cookie = request.cookies.get(CSRF_COOKIE, "")
    header = request.headers.get("X-CSRF-Token", "")
    if not cookie or not header:
        return False
    return hmac.compare_digest(cookie, header)


def reject_csrf():
    return jsonify({"ok": False, "error": "Refresh the page and try again.", "code": "CSRF"}), 403


def client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded and current_app.config.get("TRUST_PROXY"):
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def rate_limit(bucket: str, limit: int, window_seconds: int) -> bool:
    if current_app.config.get("TESTING"):
        limit = max(limit, 50)
    now = time.time()
    store = current_app.extensions.setdefault("rate_limits", {})
    key = f"{bucket}:{client_ip()}"
    hits = [stamp for stamp in store.get(key, []) if now - stamp < window_seconds]
    if len(hits) >= limit:
        store[key] = hits
        return False
    hits.append(now)
    store[key] = hits
    return True


def too_many():
    return jsonify({"ok": False, "error": "Too many requests. Try again shortly.", "code": "RATE_LIMIT"}), 429


def load_session():
    raw = request.cookies.get(SESSION_COOKIE)
    if not raw:
        return None, None
    session = AuthSession.query.filter_by(token_hash=hash_token(raw), revoked_at=None).first()
    if session is None or session.expires_at < utcnow():
        return None, None
    user = db.session.get(User, session.user_id)
    if user is None or not user.is_active:
        return None, None
    return user, session


def require_user(admin: bool = False):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not csrf_ok():
                return reject_csrf()
            user, session = load_session()
            if user is None:
                return jsonify({"ok": False, "error": "Sign in required.", "code": "UNAUTHENTICATED"}), 401
            if admin and user.role != "ADMIN":
                return jsonify({"ok": False, "error": "Administrator access is required.", "code": "FORBIDDEN"}), 403
            request.user = user
            request.auth_session = session
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def optional_user():
    user, _session = load_session()
    return user


def issue_session(user: User, remember: bool) -> tuple[str, int]:
    raw = new_token()
    hours = 24 * 14 if remember else 12
    max_age = hours * 3600
    db.session.add(AuthSession(
        user_id=user.id,
        token_hash=hash_token(raw),
        expires_at=utcnow() + timedelta(seconds=max_age),
        remember=remember,
    ))
    return raw, max_age


def revoke_all_sessions(user_id: int, except_session_id: int | None = None):
    query = AuthSession.query.filter_by(user_id=user_id, revoked_at=None)
    if except_session_id is not None:
        query = query.filter(AuthSession.id != except_session_id)
    for session in query.all():
        session.revoked_at = utcnow()
