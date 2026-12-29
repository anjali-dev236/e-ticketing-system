"""Unit tests: validators and booking-service rules, tested without HTTP."""
from datetime import datetime, timedelta

import pytest

from app.extensions import db
from app.models import Booking, TicketType
from app.services.booking_service import BookingError, cancel_booking, cancel_event, check_in, create_booking
from app.services.validators import parse_quantities, password_problems, validate_registration
from conftest import make_event, make_user


# ---------------------------------------------------------------- validators
def test_ut01_valid_registration_has_no_errors():
    data, errors = validate_registration({"full_name": "Riya Patel", "email": "Riya@Example.com",
                                          "phone": "9876543210", "password": "Secure@123",
                                          "confirm_password": "Secure@123"})
    assert errors == {} and data["email"] == "riya@example.com"


def test_ut02_invalid_email_and_phone_rejected():
    _, errors = validate_registration({"full_name": "Riya", "email": "riya@", "phone": "12345",
                                       "password": "Secure@123", "confirm_password": "Secure@123"})
    assert "email" in errors and "phone" in errors


def test_ut03_weak_password_lists_every_missing_rule():
    assert password_problems("abc") == ["at least 8 characters", "an uppercase letter",
                                        "a digit", "a special character"]


def test_ut04_password_mismatch_detected():
    _, errors = validate_registration({"full_name": "Riya Patel", "email": "r@x.com", "phone": "9876543210",
                                       "password": "Secure@123", "confirm_password": "Secure@124"})
    assert errors == {"confirm_password": "Passwords do not match."}


def test_ut05_quantity_limit_of_ten_enforced(app):
    event = make_event()
    tid = event.ticket_types[0].ticket_type_id
    _, error = parse_quantities({f"qty_{tid}": "11"}, event.ticket_types, 10)
    assert "at most 10" in error


def test_ut06_zero_tickets_rejected(app):
    event = make_event()
    _, error = parse_quantities({}, event.ticket_types, 10)
    assert error == "Select at least one ticket."


# ------------------------------------------------------------ booking rules
def test_ut07_booking_decrements_inventory_and_issues_tickets(app):
    user, event = make_user(), make_event()
    tt = event.ticket_types[0]
    booking = create_booking(user, event, {tt.ticket_type_id: 3})
    assert booking.status == "Confirmed" and len(booking.tickets) == 3
    assert str(booking.total_amount) == "1500.00"
    assert db.session.get(TicketType, tt.ticket_type_id).available_quantity == 7
    assert len({t.ticket_code for t in booking.tickets}) == 3          # unique codes


def test_ut08_overbooking_rejected_and_nothing_saved(app):
    user, event = make_user(), make_event(tiers=(("General", "500", 2),))
    tid = event.ticket_types[0].ticket_type_id
    with pytest.raises(BookingError, match="Only 2"):
        create_booking(user, event, {tid: 3})
    assert Booking.query.count() == 0
    assert db.session.get(TicketType, tid).available_quantity == 2


def test_ut09_cancelled_event_cannot_be_booked(app):
    user, event = make_user(), make_event(status="Cancelled")
    with pytest.raises(BookingError, match="not open"):
        create_booking(user, event, {event.ticket_types[0].ticket_type_id: 1})


def test_ut10_started_event_cannot_be_booked(app):
    user, event = make_user(), make_event()
    event.start_datetime = datetime.now() - timedelta(minutes=5)
    db.session.commit()
    with pytest.raises(BookingError, match="already started"):
        create_booking(user, event, {event.ticket_types[0].ticket_type_id: 1})


def test_ut11_cancel_booking_releases_tickets(app):
    user, event = make_user(), make_event()
    tid = event.ticket_types[0].ticket_type_id
    booking = create_booking(user, event, {tid: 4})
    cancel_booking(booking, user)
    assert booking.status == "Cancelled" and booking.cancelled_at is not None
    assert all(t.status == "Cancelled" for t in booking.tickets)
    assert db.session.get(TicketType, tid).available_quantity == 10


def test_ut12_user_cannot_cancel_someone_elses_booking(app):
    owner, other, event = make_user(), make_user("other@test.com"), make_event()
    booking = create_booking(owner, event, {event.ticket_types[0].ticket_type_id: 1})
    with pytest.raises(BookingError, match="your own"):
        cancel_booking(booking, other)


def test_ut13_check_in_marks_ticket_used_once(app):
    user, event = make_user(), make_event()
    booking = create_booking(user, event, {event.ticket_types[0].ticket_type_id: 1})
    code = booking.tickets[0].ticket_code
    assert check_in(code.lower()).status == "Used"                    # case-insensitive
    with pytest.raises(BookingError, match="already used"):
        check_in(code)


def test_ut14_unknown_or_cancelled_ticket_rejected_at_check_in(app):
    user, event = make_user(), make_event()
    booking = create_booking(user, event, {event.ticket_types[0].ticket_type_id: 1})
    cancel_booking(booking, user)
    with pytest.raises(BookingError, match="cancelled"):
        check_in(booking.tickets[0].ticket_code)
    with pytest.raises(BookingError, match="No ticket"):
        check_in("TKNOTREAL00")


def test_ut15_cancel_event_cancels_all_bookings(app):
    a, b, event = make_user(), make_user("b@test.com"), make_event()
    tid = event.ticket_types[0].ticket_type_id
    create_booking(a, event, {tid: 2})
    create_booking(b, event, {tid: 3})
    assert cancel_event(event) == 2
    assert event.status == "Cancelled"
    assert Booking.query.filter_by(status="Confirmed").count() == 0
    assert db.session.get(TicketType, tid).available_quantity == 10
