"""Customer booking flow: book, view bookings, view e-ticket, cancel."""
from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for

from ..extensions import db
from ..models import Booking, Event
from ..security import login_required
from ..services.booking_service import BookingError, cancel_booking, create_booking
from ..services.validators import parse_quantities

bookings_bp = Blueprint("bookings", __name__)


def _own_booking(ref: str) -> Booking:
    booking = Booking.query.filter_by(booking_ref=ref).first()
    # Another user's booking returns 404, so references cannot be probed.
    if booking is None or (booking.user_id != g.user.user_id and not g.user.is_admin):
        abort(404)
    return booking


@bookings_bp.route("/events/<int:event_id>/book", methods=["POST"])
@login_required
def book(event_id):
    event = db.session.get(Event, event_id) or abort(404)
    if g.user.is_admin:
        flash("Administrator accounts cannot book tickets.", "warning")
        return redirect(url_for("events.detail", event_id=event_id))
    quantities, error = parse_quantities(request.form, event.ticket_types,
                                         current_app.config["MAX_TICKETS_PER_BOOKING"])
    if error:
        flash(error, "danger")
        return redirect(url_for("events.detail", event_id=event_id))
    try:
        booking = create_booking(g.user, event, quantities)
    except BookingError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("events.detail", event_id=event_id))
    flash(f"Booking confirmed! Reference {booking.booking_ref}.", "success")
    return redirect(url_for("bookings.ticket", ref=booking.booking_ref))


@bookings_bp.route("/my-bookings")
@login_required
def my_bookings():
    bookings = g.user.bookings.order_by(Booking.booked_at.desc()).all()
    return render_template("bookings/my_bookings.html", bookings=bookings)


@bookings_bp.route("/bookings/<ref>")
@login_required
def ticket(ref):
    return render_template("bookings/ticket.html", booking=_own_booking(ref))


@bookings_bp.route("/bookings/<ref>/cancel", methods=["POST"])
@login_required
def cancel(ref):
    booking = _own_booking(ref)
    try:
        cancel_booking(booking, g.user)
    except BookingError as exc:
        flash(str(exc), "danger")
    else:
        flash(f"Booking {booking.booking_ref} has been cancelled and the tickets released.", "info")
    return redirect(url_for("bookings.my_bookings"))
