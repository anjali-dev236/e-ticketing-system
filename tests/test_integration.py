"""Integration tests: HTTP routes + services + database together (Flask test client)."""
from datetime import datetime, timedelta

from app.models import Booking, Event, User
from conftest import PASSWORD, login, make_event, make_user


def test_it01_register_creates_account_and_logs_in(client, app):
    r = client.post("/register", data={"full_name": "Aarav Shah", "email": "aarav@test.com", "phone": "9876543210",
                                       "password": PASSWORD, "confirm_password": PASSWORD})
    assert r.status_code == 302 and "/events" in r.headers["Location"]
    with app.app_context():
        user = User.query.filter_by(email="aarav@test.com").first()
        assert user.role == "customer" and user.password_hash != PASSWORD   # stored hashed


def test_it02_duplicate_email_rejected(client, app):
    with app.app_context():
        make_user("dup@test.com")
    r = client.post("/register", data={"full_name": "Dup User", "email": "dup@test.com", "phone": "9876543210",
                                       "password": PASSWORD, "confirm_password": PASSWORD})
    assert r.status_code == 200 and b"already exists" in r.data


def test_it03_wrong_password_shows_generic_error(client, app):
    with app.app_context():
        make_user()
    r = login(client, password="Wrong@123")
    assert b"Invalid email or password." in r.data


def test_it04_book_requires_login(client, app):
    with app.app_context():
        event = make_event()
        eid, tid = event.event_id, event.ticket_types[0].ticket_type_id
    r = client.post(f"/events/{eid}/book", data={f"qty_{tid}": "1"})
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_it05_customer_books_and_sees_e_ticket(client, app):
    with app.app_context():
        make_user()
        event = make_event()
        eid, tid = event.event_id, event.ticket_types[0].ticket_type_id
    login(client)
    r = client.post(f"/events/{eid}/book", data={f"qty_{tid}": "2"}, follow_redirects=True)
    assert b"Booking confirmed" in r.data and r.data.count(b"TK") >= 2
    r = client.get("/my-bookings")
    assert b"Rock Night" in r.data


def test_it06_other_users_booking_returns_404(client, app):
    with app.app_context():
        owner = make_user("owner@test.com")
        make_user("intruder@test.com")
        event = make_event()
        from app.services.booking_service import create_booking
        ref = create_booking(owner, event, {event.ticket_types[0].ticket_type_id: 1}).booking_ref
    login(client, "intruder@test.com")
    assert client.get(f"/bookings/{ref}").status_code == 404


def test_it07_customer_cannot_open_admin_pages(client, app):
    with app.app_context():
        make_user()
    login(client)
    assert client.get("/admin/").status_code == 403


def test_it08_admin_creates_event_with_ticket_types(client, app):
    with app.app_context():
        make_user("admin@test.com", role="admin")
    login(client, "admin@test.com")
    start = datetime.now() + timedelta(days=5)
    r = client.post("/admin/events/new", data={
        "title": "Jazz Evening", "description": "An evening of live jazz music with local artists.",
        "category_id": "1", "venue_id": "1", "status": "Scheduled",
        "start_datetime": start.strftime("%Y-%m-%dT%H:%M"),
        "end_datetime": (start + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"),
        "tier_name_0": "General", "tier_price_0": "400", "tier_qty_0": "100",
        "tier_name_1": "VIP", "tier_price_1": "900", "tier_qty_1": "20"})
    assert r.status_code == 302
    with app.app_context():
        event = Event.query.filter_by(title="Jazz Evening").one()
        assert [t.name for t in event.ticket_types] == ["General", "VIP"]


def test_it09_event_over_venue_capacity_rejected(client, app):
    with app.app_context():
        make_user("admin@test.com", role="admin")
    login(client, "admin@test.com")
    start = datetime.now() + timedelta(days=5)
    r = client.post("/admin/events/new", data={
        "title": "Huge Show", "description": "A show that is far too large for this venue.",
        "category_id": "1", "venue_id": "1", "status": "Scheduled",
        "start_datetime": start.strftime("%Y-%m-%dT%H:%M"),
        "end_datetime": (start + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"),
        "tier_name_0": "General", "tier_price_0": "100", "tier_qty_0": "600"})
    assert r.status_code == 200 and b"exceed the venue capacity" in r.data


def test_it10_search_filters_by_keyword(client, app):
    with app.app_context():
        make_event("Rock Night")
        make_event("Chess Workshop")
    r = client.get("/events/?q=chess")
    assert b"Chess Workshop" in r.data and b"Rock Night" not in r.data


def test_it11_admin_check_in_page(client, app):
    with app.app_context():
        make_user("admin@test.com", role="admin")
        cust, event = make_user(), make_event()
        from app.services.booking_service import create_booking
        code = create_booking(cust, event, {event.ticket_types[0].ticket_type_id: 1}).tickets[0].ticket_code
    login(client, "admin@test.com")
    r = client.post("/admin/check-in", data={"ticket_code": code})
    assert b"Entry allowed" in r.data
    r = client.post("/admin/check-in", data={"ticket_code": code})
    assert b"already used" in r.data


def test_it12_csrf_blocks_post_without_token(app):
    app.config["CSRF_ENABLED"] = True
    r = app.test_client().post("/login", data={"email": "a@b.com", "password": "x"})
    assert r.status_code == 400


def test_it13_health_api_and_security_headers(client):
    r = client.get("/api/health")
    assert r.get_json()["database"] == "connected"
    assert r.headers["X-Frame-Options"] == "DENY"


def test_it14_cancelled_event_cannot_be_edited(client, app):
    with app.app_context():
        make_user("admin@test.com", role="admin")
        eid = make_event(status="Cancelled").event_id
    login(client, "admin@test.com")
    r = client.get(f"/admin/events/{eid}/edit", follow_redirects=True)
    assert b"cannot be edited" in r.data
