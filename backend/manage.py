"""Create the first administrator from environment variables.

ADMIN_EMAIL and ADMIN_PASSWORD must be set in the shell. They are not stored in source.
"""

import os
import sys

from app import app
from extensions import db
from models import User, UserPreference
from security import hash_password, validate_email, validate_name, validate_password


def create_admin():
    email = validate_email(os.environ.get("ADMIN_EMAIL", ""))
    password = os.environ.get("ADMIN_PASSWORD", "")
    name = validate_name(os.environ.get("ADMIN_NAME", "Platform Admin"))
    if not email or not name:
        raise SystemExit("Set ADMIN_EMAIL to a valid address and ADMIN_NAME to at least two characters.")
    problem = validate_password(password)
    if problem:
        raise SystemExit(problem)
    with app.app_context():
        user = User.query.filter_by(email=email).first()
        if user is None:
            user = User(
                full_name=name,
                email=email,
                password_hash=hash_password(password),
                role="ADMIN",
                is_verified=True,
                is_active=True,
            )
            db.session.add(user)
            db.session.flush()
            db.session.add(UserPreference(user_id=user.id))
        else:
            user.full_name = name
            user.password_hash = hash_password(password)
            user.role = "ADMIN"
            user.is_verified = True
            user.is_active = True
        db.session.commit()
        print(f"Administrator ready: {email}")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "create-admin":
        create_admin()
    else:
        raise SystemExit("Usage: python manage.py create-admin")
