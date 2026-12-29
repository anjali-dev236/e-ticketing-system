"""
Shared fixtures: every test gets a fresh app bound to an in-memory SQLite
database (TestingConfig, CSRF off), so tests are isolated and need no MySQL.
"""
import sys
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import Category, Event, TicketType, User, Venue  # noqa: E402

PASSWORD = "Secure@123"


@pytest.fixture
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        db.session.add_all([Category(category_id=1, name="Music"),
                            Venue(venue_id=1, name="Test Hall", address="1 Main Road", city="Mumbai", capacity=500)])
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def make_user(email="user@test.com", role="customer", active=True) -> User:
    user = User(full_name="Test User", email=email, phone="9876543210", role=role, is_active=active)
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    return user


def make_event(title="Rock Night", days=10, status="Scheduled", tiers=(("General", "500", 10),)) -> Event:
    start = datetime.now() + timedelta(days=days)
    event = Event(title=title, description="A test event description long enough.", category_id=1, venue_id=1,
                  start_datetime=start, end_datetime=start + timedelta(hours=3), status=status)
    for name, price, qty in tiers:
        event.ticket_types.append(TicketType(name=name, price=Decimal(price), total_quantity=qty,
                                             available_quantity=qty))
    db.session.add(event)
    db.session.commit()
    return event


def login(client, email="user@test.com", password=PASSWORD):
    return client.post("/login", data={"email": email, "password": password})
