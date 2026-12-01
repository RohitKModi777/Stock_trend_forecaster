from flask import Blueprint, jsonify, request

from services import store
from services.security import public_user, require_user, revoke_all_sessions

admin_bp = Blueprint("admin", __name__)


@admin_bp.get("/admin/stats")
@require_user(admin=True)
def stats():
    data = store.user_stats()
    data["ok"] = True
    return jsonify(data)


@admin_bp.get("/admin/users")
@require_user(admin=True)
def users():
    query = (request.args.get("q") or "").strip().lower()
    rows = store.list_users(query=query, limit=200)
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


@admin_bp.post("/admin/users/<user_id>/active")
@require_user(admin=True)
def set_active(user_id: str):
    if str(user_id) == str(request.user.id):
        return jsonify({"ok": False, "error": "You cannot disable your own account."}), 400
    user = store.find_user_by_id(user_id)
    if user is None:
        return jsonify({"ok": False, "error": "User not found."}), 404
    body = request.get_json(silent=True) or {}
    active = bool(body.get("is_active"))
    user = store.update_user(user.id, fields={"is_active": active})
    if not user.is_active:
        revoke_all_sessions(user.id)
    return jsonify({"ok": True, "user": public_user(user)})


@admin_bp.post("/admin/users/<user_id>/role")
@require_user(admin=True)
def set_role(user_id: str):
    if str(user_id) == str(request.user.id):
        return jsonify({"ok": False, "error": "You cannot change your own role."}), 400
    role = ((request.get_json(silent=True) or {}).get("role") or "").upper()
    if role not in {"USER", "ADMIN"}:
        return jsonify({"ok": False, "error": "Role must be USER or ADMIN."}), 400
    user = store.find_user_by_id(user_id)
    if user is None:
        return jsonify({"ok": False, "error": "User not found."}), 404
    if user.role == "ADMIN" and role == "USER":
        if store.count_active_admins() <= 1:
            return jsonify({"ok": False, "error": "The last active administrator cannot be removed."}), 400
    user = store.update_user(user.id, fields={"role": role})
    return jsonify({"ok": True, "user": public_user(user)})
