import json
import smtplib
from email.message import EmailMessage
from email.utils import parseaddr
from pathlib import Path

import requests
from flask import current_app


def _wrap(title: str, body: str, link: str | None = None) -> str:
    button = ""
    if link:
        button = (
            f'<p style="margin:24px 0"><a href="{link}" '
            'style="background:#d7b56d;color:#102033;text-decoration:none;'
            'padding:12px 18px;border-radius:999px;font-weight:700">'
            "Open the link</a></p>"
            f'<p style="color:#5c6b7a;font-size:13px">Or copy this address:<br>{link}</p>'
        )
    return f"""<!doctype html>
<html><body style="margin:0;background:#0e141b;color:#e7eef6;font-family:Segoe UI,sans-serif">
  <div style="max-width:560px;margin:0 auto;padding:32px 20px">
    <p style="letter-spacing:.14em;text-transform:uppercase;color:#93a1b3;font-size:12px">StockTrend</p>
    <h1 style="font-weight:500;font-size:28px">{title}</h1>
    <div style="background:#141c26;border:1px solid #2a3644;border-radius:16px;padding:20px">
      {body}
      {button}
    </div>
    <p style="color:#93a1b3;font-size:12px">This message was sent because of an action on a StockTrend account.</p>
  </div>
</body></html>"""


def verification_message(name: str, link: str) -> tuple[str, str, str]:
    subject = "Confirm your StockTrend email"
    text = f"Hello {name},\n\nConfirm your email by opening this link within 24 hours:\n{link}\n"
    html = _wrap("Confirm your email", f"<p>Hello {name}, confirm this address to open the desk.</p>", link)
    return subject, text, html


def welcome_message(name: str) -> tuple[str, str, str]:
    subject = "Your StockTrend account is ready"
    text = f"Hello {name},\n\nYour email is confirmed. You can sign in and open the forecasting desk.\n"
    html = _wrap("Your account is ready", f"<p>Hello {name}, your email is confirmed. Sign in to open the desk.</p>")
    return subject, text, html


def reset_message(name: str, link: str) -> tuple[str, str, str]:
    subject = "Reset your StockTrend password"
    text = (
        f"Hello {name},\n\nA password reset was requested. This link expires in 30 minutes "
        f"and works once:\n{link}\n\nIf you did not ask for this, you can ignore the message.\n"
    )
    html = _wrap(
        "Reset your password",
        f"<p>Hello {name}, this link expires in 30 minutes and works once. If you did not ask for it, ignore this message.</p>",
        link,
    )
    return subject, text, html


def password_changed_message(name: str) -> tuple[str, str, str]:
    subject = "Your StockTrend password was changed"
    text = f"Hello {name},\n\nThe password on your StockTrend account was just changed. If this was not you, reset it immediately.\n"
    html = _wrap("Password changed", f"<p>Hello {name}, the password on your account was just changed.</p>")
    return subject, text, html


def send_email(to: str, subject: str, text: str, html: str):
    message = {"to": to, "subject": subject, "text": text, "html": html}
    backend = current_app.config.get("MAIL_BACKEND", "file")
    if backend == "memory":
        current_app.extensions.setdefault("mail_outbox", []).append(message)
        return
    if backend == "brevo_api":
        _send_brevo_api(message)
        return
    if backend == "apps_script":
        _send_apps_script(message)
        return
    if backend == "resend_api":
        _send_resend_api(message)
        return
    if backend == "smtp":
        _send_smtp(message)
        return
    folder = Path(current_app.config["MAIL_OUTBOX_DIR"])
    folder.mkdir(parents=True, exist_ok=True)
    stamp = utc_stamp()
    path = folder / f"{stamp}.json"
    path.write_text(json.dumps(message, indent=2), encoding="utf-8")
    current_app.logger.info("Email for %s written to %s", to, path)


def _send_brevo_api(message: dict):
    config = current_app.config
    sender_name, sender_email = parseaddr(config["MAIL_FROM"])
    payload = {
        "sender": {"name": sender_name or "StockTrend", "email": sender_email or config["MAIL_FROM"]},
        "to": [{"email": message["to"]}],
        "subject": message["subject"],
        "textContent": message["text"],
        "htmlContent": message["html"],
    }
    resp = requests.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={"api-key": config["BREVO_API_KEY"], "content-type": "application/json", "accept": "application/json"},
        json=payload,
        timeout=20,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Brevo API error {resp.status_code}: {resp.text}")


def _send_resend_api(message: dict):
    config = current_app.config
    resp = requests.post(
        "https://api.resend.com/emails",
        headers={"Authorization": f"Bearer {config['RESEND_API_KEY']}", "Content-Type": "application/json"},
        json={
            "from": config["MAIL_FROM"],
            "to": [message["to"]],
            "subject": message["subject"],
            "text": message["text"],
            "html": message["html"],
        },
        timeout=20,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Resend API error {resp.status_code}: {resp.text}")


def _send_apps_script(message: dict):
    config = current_app.config
    resp = requests.post(
        config["APPS_SCRIPT_MAIL_URL"],
        json=message,
        timeout=20,
        allow_redirects=True,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Apps Script mail error {resp.status_code}: {resp.text}")


def utc_stamp() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def _deliver_smtp(email: EmailMessage, host: str, port: int, username: str, password: str, use_tls: bool):
    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=12) as server:
            if username:
                server.login(username, password)
            server.send_message(email)
        return
    with smtplib.SMTP(host, port, timeout=12) as server:
        if use_tls:
            server.starttls()
        if username:
            server.login(username, password)
        server.send_message(email)


def _send_smtp(message: dict):
    config = current_app.config
    email = EmailMessage()
    email["Subject"] = message["subject"]
    email["From"] = config["MAIL_FROM"]
    email["To"] = message["to"]
    email.set_content(message["text"])
    email.add_alternative(message["html"], subtype="html")
    host = config["SMTP_HOST"]
    port = int(config["SMTP_PORT"])
    username = config.get("SMTP_USERNAME", "")
    password = config.get("SMTP_PASSWORD", "")
    use_tls = config.get("SMTP_USE_TLS", True)
    try:
        _deliver_smtp(email, host, port, username, password, use_tls)
    except (OSError, TimeoutError) as exc:
        # Render and several cloud hosts block port 587; Brevo also accepts STARTTLS on port 2525.
        if "brevo" in host.lower() and port != 2525:
            current_app.logger.warning("SMTP port %s failed (%s); retrying Brevo on port 2525", port, exc)
            _deliver_smtp(email, host, 2525, username, password, True)
            return
        raise
