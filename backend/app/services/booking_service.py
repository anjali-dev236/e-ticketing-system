"""
Booking business rules: create a booking, cancel it, check a ticket in.

Seat inventory is decremented with a *conditional* UPDATE
    UPDATE ticket_types SET available_quantity = available_quantity - :q
    WHERE ticket_type_id = :id AND available_quantity >= :q
so two customers can never both take the last ticket: the second UPDATE
matches 0 rows and the whole transaction is rolled back.
"""
import secrets
import string
from datetime import datetime
from decimal import Decimal

from sqlalchemy import update

from ..extensions import db
from ..models import Booking, BookingItem, Event, Ticket, TicketType

REF_ALPHABET = string.ascii_uppercase + string.digits


class BookingError(Exception):
    """A business-rule violation that should be shown to the user."""


def _unique_code(model_column, prefix: str, length: int) -> str:
    while True:
        code = prefix + "".join(secrets.choice(REF_ALPHABET) for _ in range(length))
        if not db.session.query(model_column).filter(model_column == code).first():
            return code


def create_booking(user, event: Event, quantities: dict[int, int]) -> Booking:
    """Book ``quantities`` ({ticket_type_id: qty}) for ``user``. Raises BookingError."""
    if event.status != "Scheduled":
        raise BookingError("This event is not open for booking.")
    if event.start_datetime <= datetime.now():
        raise BookingError("This event has already started.")

    types = {t.ticket_type_id: t for t in event.ticket_types}
    if not quantities or any(tid not in types for tid in quantities):
        raise BookingError("Invalid ticket selection.")

    try:
        total = Decimal("0.00")
        booking = Booking(booking_ref=_unique_code(Booking.booking_ref, "BK", 8),
                          user_id=user.user_id, event_id=event.event_id,
                          total_amount=Decimal("0.00"), status="Confirmed")
        db.session.add(booking)
        for tid, qty in quantities.items():
            result = db.session.execute(
                update(TicketType)
                .where(TicketType.ticket_type_id == tid, TicketType.available_quantity >= qty)
                .values(available_quantity=TicketType.available_quantity - qty)
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                db.session.rollback()
                left = db.session.get(TicketType, tid)
                raise BookingError(f"Only {left.available_quantity} '{left.name}' "
                                   f"ticket(s) are left. Please reduce the quantity.")
            price = types[tid].price
            booking.items.append(BookingItem(ticket_type_id=tid, quantity=qty, unit_price=price))
            for _ in range(qty):
                booking.tickets.append(Ticket(ticket_code=_unique_code(Ticket.ticket_code, "TK", 10),
                                              ticket_type_id=tid, status="Valid"))
            total += price * qty
        booking.total_amount = total
        db.session.commit()
    except BookingError:
        db.session.rollback()
        raise
    except Exception:
        db.session.rollback()
        raise
    for t in event.ticket_types:
        db.session.refresh(t)
    return booking


def _release(booking: Booking) -> None:
    for item in booking.items:
        db.session.execute(
            update(TicketType)
            .where(TicketType.ticket_type_id == item.ticket_type_id)
            .values(available_quantity=TicketType.available_quantity + item.quantity)
            .execution_options(synchronize_session=False)
        )
    for ticket in booking.tickets:
        ticket.status = "Cancelled"
    booking.status = "Cancelled"
    booking.cancelled_at = datetime.now()


def cancel_booking(booking: Booking, user) -> None:
    """Customer cancels their own booking before the event starts."""
    if booking.user_id != user.user_id:
        raise BookingError("You can only cancel your own bookings.")
    if booking.status != "Confirmed":
        raise BookingError("This booking is already cancelled.")
    if booking.event.start_datetime <= datetime.now():
        raise BookingError("Bookings cannot be cancelled after the event has started.")
    if any(t.status == "Used" for t in booking.tickets):
        raise BookingError("A ticket in this booking has already been used.")
    _release(booking)
    db.session.commit()


def cancel_event(event: Event) -> int:
    """Admin cancels an event: every confirmed booking is cancelled. Returns how many."""
    if event.status == "Cancelled":
        raise BookingError("Event is already cancelled.")
    count = 0
    for booking in event.bookings.filter_by(status="Confirmed"):
        _release(booking)
        count += 1
    event.status = "Cancelled"
    db.session.commit()
    return count


def check_in(ticket_code: str) -> Ticket:
    """Admin verifies a ticket code at the venue and marks it Used."""
    code = (ticket_code or "").strip().upper()
    ticket = Ticket.query.filter_by(ticket_code=code).first()
    if ticket is None:
        raise BookingError("No ticket found with this code.")
    if ticket.status == "Used":
        raise BookingError(f"Ticket already used at {ticket.checked_in_at:%d %b %Y %I:%M %p}.")
    if ticket.status == "Cancelled":
        raise BookingError("This ticket has been cancelled.")
    if ticket.booking.event.status != "Scheduled":
        raise BookingError("This event is not active.")
    ticket.status = "Used"
    ticket.checked_in_at = datetime.now()
    db.session.commit()
    return ticket
