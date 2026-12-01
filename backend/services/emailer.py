import json
import smtplib
from email.message import EmailMessage
from pathlib import Path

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
    if backend == "smtp":
        _send_smtp(message)
        return
    folder = Path(current_app.config["MAIL_OUTBOX_DIR"])
    folder.mkdir(parents=True, exist_ok=True)
    stamp = utc_stamp()
    path = folder / f"{stamp}.json"
    path.write_text(json.dumps(message, indent=2), encoding="utf-8")
    current_app.logger.info("Email for %s written to %s", to, path)


def utc_stamp() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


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
    if config.get("SMTP_USE_TLS", True):
        with smtplib.SMTP(host, port, timeout=20) as server:
            server.starttls()
            if config.get("SMTP_USERNAME"):
                server.login(config["SMTP_USERNAME"], config["SMTP_PASSWORD"])
            server.send_message(email)
    else:
        with smtplib.SMTP(host, port, timeout=20) as server:
            if config.get("SMTP_USERNAME"):
                server.login(config["SMTP_USERNAME"], config["SMTP_PASSWORD"])
            server.send_message(email)
