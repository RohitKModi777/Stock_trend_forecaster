from datetime import timedelta

from flask import Blueprint, current_app, jsonify, request

from services.emailer import password_changed_message, reset_message, send_email, verification_message, welcome_message
from services.models import AuthSession, EmailVerificationToken, PasswordResetToken, User, UserPreference, db, utcnow
from services.mongo_db import upsert_user, upsert_session, upsert_email_token, upsert_reset_token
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


def _issue_verification(user: User, purpose: str = "verify", new_email: str | None = None) -> str:
    EmailVerificationToken.query.filter_by(user_id=user.id, purpose=purpose, used_at=None).update(
        {"used_at": utcnow()}
    )
    raw = new_token()
    hours = 24
    db.session.add(EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_token(raw),
        purpose=purpose,
        new_email=new_email,
        expires_at=utcnow() + timedelta(hours=hours),
    ))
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
    if User.query.filter_by(email=email).first():
        return jsonify({"ok": False, "error": "An account with that email already exists."}), 409

    user = User(full_name=name, email=email, password_hash=hash_password(password), role="USER")
    db.session.add(user)
    db.session.flush()
    db.session.add(UserPreference(user_id=user.id))
    raw = _issue_verification(user)
    db.session.commit()
    # Mirror to MongoDB
    upsert_user(user)
    tok_row = EmailVerificationToken.query.filter_by(token_hash=hash_token(raw)).first()
    if tok_row:
        upsert_email_token(tok_row)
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
    user = User.query.filter_by(email=email).first() if email else None
    if user is None or not verify_password(password, user.password_hash):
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
    user.last_login = utcnow()
    user.updated_at = utcnow()
    db.session.commit()
    # Mirror updated user + new session to MongoDB
    upsert_user(user)
    new_session = AuthSession.query.filter_by(token_hash=hash_token(raw)).first()
    if new_session:
        upsert_session(new_session)
    response = jsonify({"ok": True, "user": public_user(user)})
    set_session_cookie(response, raw, max_age)
    set_csrf_cookie(response)
    return response


@auth_bp.post("/logout")
@require_user()
def logout():
    request.auth_session.revoked_at = utcnow()
    db.session.commit()
    # Mirror revoked session to MongoDB
    upsert_session(request.auth_session)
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
    session.expires_at = utcnow() + timedelta(hours=hours)
    db.session.commit()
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
    row = EmailVerificationToken.query.filter_by(token_hash=hash_token(token)).first()
    if row is None or row.used_at is not None or row.expires_at < utcnow():
        return jsonify({"ok": False, "error": "This confirmation link is invalid or expired.", "code": "INVALID_TOKEN"}), 400
    user = db.session.get(User, row.user_id)
    if user is None or not user.is_active:
        return jsonify({"ok": False, "error": "This confirmation link is invalid or expired.", "code": "INVALID_TOKEN"}), 400
    if row.purpose == "email_change" and row.new_email:
        if User.query.filter(User.email == row.new_email, User.id != user.id).first():
            return jsonify({"ok": False, "error": "That email is already in use."}), 409
        user.email = row.new_email
        user.pending_email = None
    else:
        user.is_verified = True
    row.used_at = utcnow()
    user.updated_at = utcnow()
    db.session.commit()
    # Mirror verified user + used token to MongoDB
    upsert_user(user)
    upsert_email_token(row)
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
    user = User.query.filter_by(email=email).first() if email else None
    if user and user.is_active and not user.is_verified:
        raw = _issue_verification(user)
        db.session.commit()
        tok_row = EmailVerificationToken.query.filter_by(token_hash=hash_token(raw)).first()
        if tok_row:
            upsert_email_token(tok_row)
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
    user = User.query.filter_by(email=email).first() if email else None
    if user and user.is_active:
        PasswordResetToken.query.filter_by(user_id=user.id, used_at=None).update({"used_at": utcnow()})
        raw = new_token()
        prt = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            expires_at=utcnow() + timedelta(minutes=30),
        )
        db.session.add(prt)
        db.session.commit()
        # Mirror reset token to MongoDB
        upsert_reset_token(prt)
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
    row = PasswordResetToken.query.filter_by(token_hash=hash_token(token)).first() if token else None
    if row is None or row.used_at is not None or row.expires_at < utcnow():
        return jsonify({"ok": False, "error": "This reset link is invalid or expired.", "code": "INVALID_TOKEN"}), 400
    user = db.session.get(User, row.user_id)
    if user is None or not user.is_active:
        return jsonify({"ok": False, "error": "This reset link is invalid or expired.", "code": "INVALID_TOKEN"}), 400
    user.password_hash = hash_password(password)
    user.updated_at = utcnow()
    row.used_at = utcnow()
    revoke_all_sessions(user.id)
    db.session.commit()
    # Mirror updated user + used reset token to MongoDB
    upsert_user(user)
    upsert_reset_token(row)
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
    request.user.password_hash = hash_password(password)
    request.user.updated_at = utcnow()
    revoke_all_sessions(request.user.id, except_session_id=request.auth_session.id)
    db.session.commit()
    # Mirror updated user to MongoDB
    upsert_user(request.user)
    try:
        subject, text, html = password_changed_message(request.user.full_name)
        send_email(request.user.email, subject, text, html)
    except Exception:
        current_app.logger.exception("Password-changed email failed")
    return jsonify({"ok": True, "message": "Password updated."})
