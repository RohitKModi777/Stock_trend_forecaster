from datetime import timedelta

from flask import Blueprint, current_app, jsonify, request

from services import store
from services.emailer import (
    password_changed_message,
    reset_message,
    send_email,
    verification_message,
    welcome_message,
)
from services.models import utcnow
from services.security import (
    clear_session_cookie,
    csrf_ok,
    hash_password,
    hash_token,
    issue_session,
    load_session,
    new_token,
    public_user,
    rate_limit,
    reject_csrf,
    require_user,
    revoke_all_sessions,
    set_csrf_cookie,
    set_session_cookie,
    too_many,
    validate_email,
    validate_name,
    validate_password,
    verify_password,
)

auth_bp = Blueprint("auth", __name__)


def _frontend(path: str) -> str:
    return current_app.config["FRONTEND_URL"].rstrip("/") + path


def _issue_verification(user, purpose: str = "verify", new_email: str | None = None) -> str:
    raw = new_token()
    store.issue_email_token(
        user_id=user.id,
        token_hash=hash_token(raw),
        purpose=purpose,
        new_email=new_email,
        expires_at=utcnow() + timedelta(hours=24),
    )
    return raw


@auth_bp.get("/csrf")
def csrf():
    response = jsonify({"ok": True})
    if not request.cookies.get("st_csrf"):
        set_csrf_cookie(response)
    return response


@auth_bp.post("/register")
def register():
    if not csrf_ok():
        return reject_csrf()
    if not rate_limit("register", 5, 600):
        return too_many()
    body = request.get_json(silent=True) or {}
    name = validate_name(body.get("full_name", ""))
    email = validate_email(body.get("email", ""))
    password = body.get("password", "")
    if not name:
        return jsonify({"ok": False, "error": "Enter your full name."}), 400
    if not email:
        return jsonify({"ok": False, "error": "Enter a valid email address."}), 400
    if password != body.get("confirm_password"):
        return jsonify({"ok": False, "error": "The passwords do not match."}), 400
    problem = validate_password(password)
    if problem:
        return jsonify({"ok": False, "error": problem}), 400
    if not body.get("accept_terms"):
        return jsonify({"ok": False, "error": "Accept the terms to create an account."}), 400
    if store.find_user_by_email(email):
        return jsonify({"ok": False, "error": "An account with that email already exists."}), 409

    user = store.create_user(
        full_name=name,
        email=email,
        password_hash=hash_password(password),
        role="USER",
    )
    raw = _issue_verification(user)
    try:
        subject, text, html = verification_message(user.full_name, _frontend(f"/verify-email?token={raw}"))
        send_email(user.email, subject, text, html)
    except Exception:
        current_app.logger.exception("Verification email failed")
        return jsonify({
            "ok": True,
            "code": "MAIL_FAILED",
            "message": "The account was created, but the confirmation email could not be sent. Use resend from the check-email page.",
        }), 201
    return jsonify({
        "ok": True,
        "message": "Check your email for a confirmation link.",
    }), 201


@auth_bp.post("/login")
def login():
    if not csrf_ok():
        return reject_csrf()
    if not rate_limit("login", 8, 600):
        return too_many()
    body = request.get_json(silent=True) or {}
    email = validate_email(body.get("email", ""))
    password = body.get("password", "")
    user = store.find_user_by_email(email) if email else None
    if user is None or not user.password_hash or not verify_password(password, user.password_hash):
        return jsonify({"ok": False, "error": "Email or password is incorrect.", "code": "INVALID_CREDENTIALS"}), 401
    if not user.is_active:
        return jsonify({"ok": False, "error": "This account is disabled.", "code": "DISABLED"}), 403
    if not user.is_verified:
        return jsonify({
            "ok": False,
            "error": "Confirm your email before signing in.",
            "code": "UNVERIFIED",
        }), 403
    remember = bool(body.get("remember"))
    raw, max_age = issue_session(user, remember)
    user = store.update_user(user.id, fields={"last_login": utcnow()})
    response = jsonify({"ok": True, "user": public_user(user)})
    set_session_cookie(response, raw, max_age)
    set_csrf_cookie(response)
    return response


@auth_bp.post("/logout")
@require_user()
def logout():
    store.revoke_session(request.auth_session.id)
    response = jsonify({"ok": True})
    clear_session_cookie(response)
    return response


@auth_bp.get("/me")
def me():
    user, session = load_session()
    if user is None:
        return jsonify({"ok": False, "error": "Sign in required.", "code": "UNAUTHENTICATED"}), 401
    if session.expires_at < utcnow():
        return jsonify({"ok": False, "error": "Sign in required.", "code": "UNAUTHENTICATED"}), 401
    return jsonify({"ok": True, "user": public_user(user)})


@auth_bp.post("/refresh")
@require_user()
def refresh():
    session = request.auth_session
    hours = 24 * 14 if session.remember else 12
    store.extend_session(session.id, utcnow() + timedelta(hours=hours))
    response = jsonify({"ok": True, "user": public_user(request.user)})
    set_session_cookie(response, request.cookies.get("st_session"), hours * 3600)
    return response


@auth_bp.post("/verify-email")
def verify_email():
    if not csrf_ok():
        return reject_csrf()
    if not rate_limit("verify", 10, 600):
        return too_many()
    token = ((request.get_json(silent=True) or {}).get("token") or "").strip()
    if not token:
        return jsonify({"ok": False, "error": "This confirmation link is missing.", "code": "INVALID_TOKEN"}), 400
    row = store.find_email_token(hash_token(token))
    if row is None or row.used_at is not None or row.expires_at < utcnow():
        return jsonify({"ok": False, "error": "This confirmation link is invalid or expired.", "code": "INVALID_TOKEN"}), 400
    user = store.find_user_by_id(row.user_id)
    if user is None or not user.is_active:
        return jsonify({"ok": False, "error": "This confirmation link is invalid or expired.", "code": "INVALID_TOKEN"}), 400
    if row.purpose == "email_change" and row.new_email:
        if store.find_user_by_email_excluding(row.new_email, user.id):
            return jsonify({"ok": False, "error": "That email is already in use."}), 409
        user = store.update_user(user.id, fields={"email": row.new_email, "pending_email": None})
    else:
        user = store.update_user(user.id, fields={"is_verified": True})
    store.mark_email_token_used(row.id)
    try:
        if row.purpose == "verify" and user.preferences and user.preferences.notify_product:
            subject, text, html = welcome_message(user.full_name)
            send_email(user.email, subject, text, html)
    except Exception:
        current_app.logger.exception("Welcome email failed")
    return jsonify({"ok": True, "message": "Email confirmed. You can sign in."})


@auth_bp.post("/resend-verification")
def resend_verification():
    if not csrf_ok():
        return reject_csrf()
    if not rate_limit("resend", 3, 600):
        return too_many()
    email = validate_email((request.get_json(silent=True) or {}).get("email", ""))
    message = "If an unverified account exists for that email, a new link is on its way."
    user = store.find_user_by_email(email) if email else None
    if user and user.is_active and not user.is_verified:
        raw = _issue_verification(user)
        try:
            subject, text, html = verification_message(user.full_name, _frontend(f"/verify-email?token={raw}"))
            send_email(user.email, subject, text, html)
        except Exception:
            current_app.logger.exception("Resend failed")
    return jsonify({"ok": True, "message": message})


@auth_bp.post("/forgot-password")
def forgot_password():
    if not csrf_ok():
        return reject_csrf()
    if not rate_limit("forgot", 5, 1800):
        return too_many()
    email = validate_email((request.get_json(silent=True) or {}).get("email", ""))
    message = "If an account exists for that email, a reset link is on its way."
    user = store.find_user_by_email(email) if email else None
    if user and user.is_active:
        raw = new_token()
        store.issue_reset_token(
            user_id=user.id,
            token_hash=hash_token(raw),
            expires_at=utcnow() + timedelta(minutes=30),
        )
        try:
            subject, text, html = reset_message(user.full_name, _frontend(f"/reset-password?token={raw}"))
            send_email(user.email, subject, text, html)
        except Exception:
            current_app.logger.exception("Reset email failed")
    return jsonify({"ok": True, "message": message})


@auth_bp.post("/reset-password")
def reset_password():
    if not csrf_ok():
        return reject_csrf()
    if not rate_limit("reset", 8, 600):
        return too_many()
    body = request.get_json(silent=True) or {}
    token = (body.get("token") or "").strip()
    password = body.get("password", "")
    if password != body.get("confirm_password"):
        return jsonify({"ok": False, "error": "The passwords do not match."}), 400
    problem = validate_password(password)
    if problem:
        return jsonify({"ok": False, "error": problem}), 400
    row = store.find_reset_token(hash_token(token)) if token else None
    if row is None or row.used_at is not None or row.expires_at < utcnow():
        return jsonify({"ok": False, "error": "This reset link is invalid or expired.", "code": "INVALID_TOKEN"}), 400
    user = store.find_user_by_id(row.user_id)
    if user is None or not user.is_active:
        return jsonify({"ok": False, "error": "This reset link is invalid or expired.", "code": "INVALID_TOKEN"}), 400
    user = store.update_user(user.id, fields={"password_hash": hash_password(password)})
    store.mark_reset_token_used(row.id)
    revoke_all_sessions(user.id)
    try:
        subject, text, html = password_changed_message(user.full_name)
        send_email(user.email, subject, text, html)
    except Exception:
        current_app.logger.exception("Password-changed email failed")
    return jsonify({"ok": True, "message": "Password updated. Sign in with the new password."})


@auth_bp.post("/change-password")
@require_user()
def change_password():
    body = request.get_json(silent=True) or {}
    current = body.get("current_password", "")
    password = body.get("password", "")
    if not verify_password(current, request.user.password_hash):
        return jsonify({"ok": False, "error": "The current password is incorrect."}), 400
    if password != body.get("confirm_password"):
        return jsonify({"ok": False, "error": "The passwords do not match."}), 400
    problem = validate_password(password)
    if problem:
        return jsonify({"ok": False, "error": problem}), 400
    user = store.update_user(request.user.id, fields={"password_hash": hash_password(password)})
    revoke_all_sessions(user.id, except_session_id=request.auth_session.id)
    try:
        subject, text, html = password_changed_message(user.full_name)
        send_email(user.email, subject, text, html)
    except Exception:
        current_app.logger.exception("Password-changed email failed")
    return jsonify({"ok": True, "message": "Password updated."})
