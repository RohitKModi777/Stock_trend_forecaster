import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

_dir = tempfile.mkdtemp(prefix="stocktrend-test-")
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_dir, "test.db").replace("\\", "/")
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["APP_ENV"] = "test"
os.environ["MAIL_BACKEND"] = "memory"
os.environ["FRONTEND_URL"] = "http://localhost:3000"
os.environ["COOKIE_SECURE"] = "0"
os.environ["MONGO_URI"] = ""

import pytest

from app import app
from services.models import db


@pytest.fixture(autouse=True)
def fresh_database():
    with app.app_context():
        db.drop_all()
        db.create_all()
        app.extensions["mail_outbox"] = []
        app.extensions["rate_limits"] = {}
    yield app


@pytest.fixture
def client(fresh_database):
    return fresh_database.test_client()
