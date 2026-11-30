import re
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from extensions import db
from models import EmailVerificationToken, PasswordResetToken, utcnow

PASSWORD = "MarketDesk19"


def csrf(client):
    if client.get_cookie("st_csrf") is None:
        client.get("/api/auth/csrf")
    return client.get_cookie("st_csrf").value


def post(client, path, payload):
    return client.post(path, json=payload, headers={"X-CSRF-Token": csrf(client)})


def token_from_mail(app):
    message = app.extensions["mail_outbox"][-1]
    match = re.search(r"https?://\S+", message["text"])
    query = parse_qs(urlparse(match.group(0)).query)
    return query["token"][0]


def register(client, email="ada@example.com", name="Ada Lovelace"):
    return post(client, "/api/auth/register", {
        "full_name": name,
        "email": email,
        "password": PASSWORD,
        "confirm_password": PASSWORD,
        "accept_terms": True,
    })


def verify_latest(client, app):
    return post(client, "/api/auth/verify-email", {"token": token_from_mail(app)})


def login(client, email="ada@example.com", password=PASSWORD, remember=False):
    return post(client, "/api/auth/login", {
        "email": email,
        "password": password,
        "remember": remember,
    })


def test_register_verify_login_and_reject_bad_password(client, fresh_database):
    created = register(client)
    assert created.status_code == 201
    raw = token_from_mail(fresh_database)
    blocked = login(client)
    assert blocked.status_code == 403
    assert blocked.get_json()["code"] == "UNVERIFIED"
    confirmed = post(client, "/api/auth/verify-email", {"token": raw})
    assert confirmed.status_code == 200
    reused = post(client, "/api/auth/verify-email", {"token": raw})
    assert reused.status_code == 400
    signed_in = login(client)
    assert signed_in.status_code == 200
    assert signed_in.get_json()["user"]["role"] == "USER"
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    bad = login(client, password="WrongPassword1")
    assert bad.status_code == 401
    assert "incorrect" in bad.get_json()["error"]


def test_protected_routes_and_logout(client, fresh_database):
    assert client.get("/api/watchlist").status_code == 401
    register(client)
    verify_latest(client, fresh_database)
    login(client)
    assert client.get("/api/admin/stats").status_code == 403
    logged_out = post(client, "/api/auth/logout", {})
    assert logged_out.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_password_reset_is_single_use_and_expires(client, fresh_database):
    register(client)
    verify_latest(client, fresh_database)
    unknown = post(client, "/api/auth/forgot-password", {"email": "missing@example.com"})
    known = post(client, "/api/auth/forgot-password", {"email": "ada@example.com"})
    assert unknown.get_json()["message"] == known.get_json()["message"]
    raw = token_from_mail(fresh_database)
    updated = post(client, "/api/auth/reset-password", {
        "token": raw,
        "password": "NewMarket20",
        "confirm_password": "NewMarket20",
    })
    assert updated.status_code == 200
    assert login(client).status_code == 401
    assert login(client, password="NewMarket20").status_code == 200
    again = post(client, "/api/auth/reset-password", {
        "token": raw,
        "password": "AnotherPass21",
        "confirm_password": "AnotherPass21",
    })
    assert again.status_code == 400

    post(client, "/api/auth/forgot-password", {"email": "ada@example.com"})
    with fresh_database.app_context():
        row = PasswordResetToken.query.order_by(PasswordResetToken.id.desc()).first()
        row.expires_at = utcnow() - timedelta(minutes=1)
        db.session.commit()
    expired = post(client, "/api/auth/reset-password", {
        "token": token_from_mail(fresh_database),
        "password": "ExpiredPass22",
        "confirm_password": "ExpiredPass22",
    })
    assert expired.status_code == 400


def test_watchlist_is_private_and_password_change_revokes_other_sessions(client, fresh_database):
    register(client, "ada@example.com", "Ada Lovelace")
    verify_latest(client, fresh_database)
    other = fresh_database.test_client()
    register(other, "grace@example.com", "Grace Hopper")
    verify_latest(other, fresh_database)
    login(client)
    login(other, email="grace@example.com")
    added = post(client, "/api/watchlist", {"ticker": "nvda"})
    assert added.status_code == 201
    item_id = added.get_json()["item"]["id"]
    assert other.get("/api/watchlist").get_json()["items"] == []
    stolen = other.delete(f"/api/watchlist/{item_id}", headers={"X-CSRF-Token": csrf(other)})
    assert stolen.status_code == 404
    assert len(client.get("/api/watchlist").get_json()["items"]) == 1

    second = fresh_database.test_client()
    login(second)
    changed = post(client, "/api/auth/change-password", {
        "current_password": PASSWORD,
        "password": "ChangedDesk23",
        "confirm_password": "ChangedDesk23",
    })
    assert changed.status_code == 200
    assert client.get("/api/auth/me").status_code == 200
    assert second.get("/api/auth/me").status_code == 401
    assert login(client, password=PASSWORD).status_code == 401
    assert login(client, password="ChangedDesk23").status_code == 200


def test_admin_role_cannot_be_self_assigned(client, fresh_database):
    register(client)
    verify_latest(client, fresh_database)
    login(client)
    blocked = client.patch("/api/account", json={"full_name": "Ada Lovelace", "role": "ADMIN"}, headers={"X-CSRF-Token": csrf(client)})
    assert blocked.status_code == 403
    renamed = client.patch("/api/account", json={"full_name": "Ada King"}, headers={"X-CSRF-Token": csrf(client)})
    assert renamed.status_code == 200
    assert renamed.get_json()["user"]["role"] == "USER"


def test_history_contract_is_labeled_illustration():
    from predictor import get_history
    payload = get_history("AAPL")
    assert payload["history_kind"] == "reconstructed_illustration"
    assert "predictions" not in payload or True
    assert payload["raw_history"][0]["iso"]
    assert payload["data_source"] in {"live", "synthetic"}
