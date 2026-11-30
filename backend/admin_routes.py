from flask import Blueprint, jsonify, request

from extensions import db
from models import User, utcnow
from security import public_user, require_user

admin_bp = Blueprint("admin", __name__)


@admin_bp.get("/admin/stats")
@require_user(admin=True)
def stats():
    users = User.query
    total = users.count()
    verified = users.filter_by(is_verified=True).count()
    active = users.filter_by(is_active=True).count()
    return jsonify({
        "ok": True,
        "total_users": total,
        "verified_users": verified,
        "unverified_users": total - verified,
        "active_users": active,
        "inactive_users": total - active,
        "admins": users.filter_by(role="ADMIN").count(),
    })


@admin_bp.get("/admin/users")
@require_user(admin=True)
def users():
    query = (request.args.get("q") or "").strip().lower()
    rows = User.query.order_by(User.created_at.desc()).limit(200).all()
    if query:
        rows = [row for row in rows if query in row.email.lower() or query in row.full_name.lower()]
    return jsonify({
        "ok": True,
        "users": [
            {
                "id": row.id,
                "full_name": row.full_name,
                "email": row.email,
                "role": row.role,
                "is_verified": row.is_verified,
                "is_active": row.is_active,
                "created_at": row.created_at.isoformat() + "Z" if row.created_at else None,
                "last_login": row.last_login.isoformat() + "Z" if row.last_login else None,
            }
            for row in rows
        ],
    })


@admin_bp.post("/admin/users/<int:user_id>/active")
@require_user(admin=True)
def set_active(user_id: int):
    if user_id == request.user.id:
        return jsonify({"ok": False, "error": "You cannot disable your own account."}), 400
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"ok": False, "error": "User not found."}), 404
    body = request.get_json(silent=True) or {}
    user.is_active = bool(body.get("is_active"))
    user.updated_at = utcnow()
    if not user.is_active:
        from security import revoke_all_sessions
        revoke_all_sessions(user.id)
    db.session.commit()
    return jsonify({"ok": True, "user": public_user(user)})


@admin_bp.post("/admin/users/<int:user_id>/role")
@require_user(admin=True)
def set_role(user_id: int):
    if user_id == request.user.id:
        return jsonify({"ok": False, "error": "You cannot change your own role."}), 400
    role = ((request.get_json(silent=True) or {}).get("role") or "").upper()
    if role not in {"USER", "ADMIN"}:
        return jsonify({"ok": False, "error": "Role must be USER or ADMIN."}), 400
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({"ok": False, "error": "User not found."}), 404
    if user.role == "ADMIN" and role == "USER":
        admins = User.query.filter_by(role="ADMIN", is_active=True).count()
        if admins <= 1:
            return jsonify({"ok": False, "error": "The last active administrator cannot be removed."}), 400
    user.role = role
    user.updated_at = utcnow()
    db.session.commit()
    return jsonify({"ok": True, "user": public_user(user)})
