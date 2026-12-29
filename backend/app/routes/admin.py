"""Administrator module: dashboard, event management, bookings, ticket check-in, users."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..extensions import db
from ..models import Booking, Event, User
from ..security import admin_required
from ..services import event_service
from ..services.booking_service import BookingError, cancel_event, check_in
from ..services.validators import validate_event

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@admin_required
def dashboard():
    recent = Booking.query.order_by(Booking.booked_at.desc()).limit(8).all()
    return render_template("admin/dashboard.html", stats=event_service.dashboard_stats(), recent=recent)


@admin_bp.route("/events")
@admin_required
def events():
    status = request.args.get("status") or ""
    query = Event.query
    if status:
        query = query.filter_by(status=status)
    return render_template("admin/events.html", events=query.order_by(Event.start_datetime.desc()).all(),
                           status=status)


def _event_form(event=None):
    categories, venues = event_service.categories(), event_service.venues()
    form, errors = {}, {}
    if request.method == "POST":
        form = request.form
        data, errors = validate_event(request.form, {c.category_id for c in categories},
                                      {v.venue_id for v in venues}, is_new=event is None)
        if not errors:
            try:
                saved = event_service.save_event(data, g.user, event)
            except ValueError as exc:
                errors["tier_0"] = str(exc)
            else:
                flash(f"Event '{saved.title}' saved.", "success")
                return redirect(url_for("admin.events"))
        flash("Please correct the highlighted fields.", "danger")
    elif event is not None:
        form = {
            "title": event.title, "description": event.description, "category_id": str(event.category_id),
            "venue_id": str(event.venue_id), "status": event.status,
            "start_datetime": event.start_datetime.strftime("%Y-%m-%dT%H:%M"),
            "end_datetime": event.end_datetime.strftime("%Y-%m-%dT%H:%M"),
        }
        for i, tt in enumerate(event.ticket_types[:3]):
            form[f"tier_name_{i}"], form[f"tier_price_{i}"], form[f"tier_qty_{i}"] = \
                tt.name, str(tt.price), str(tt.total_quantity)
    return render_template("admin/event_form.html", event=event, form=form, errors=errors,
                           categories=categories, venues=venues)


@admin_bp.route("/events/new", methods=["GET", "POST"])
@admin_required
def new_event():
    return _event_form()


@admin_bp.route("/events/<int:event_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_event(event_id):
    event = db.session.get(Event, event_id) or abort(404)
    if event.status == "Cancelled":
        flash("A cancelled event cannot be edited.", "warning")
        return redirect(url_for("admin.events"))
    return _event_form(event)


@admin_bp.route("/events/<int:event_id>/cancel", methods=["POST"])
@admin_required
def cancel_event_view(event_id):
    event = db.session.get(Event, event_id) or abort(404)
    try:
        n = cancel_event(event)
    except BookingError as exc:
        flash(str(exc), "danger")
    else:
        flash(f"Event '{event.title}' cancelled; {n} booking(s) cancelled and tickets released.", "info")
    return redirect(url_for("admin.events"))


@admin_bp.route("/bookings")
@admin_required
def bookings():
    status = request.args.get("status") or ""
    event_id = request.args.get("event", type=int)
    query = Booking.query
    if status:
        query = query.filter_by(status=status)
    if event_id:
        query = query.filter_by(event_id=event_id)
    return render_template("admin/bookings.html", bookings=query.order_by(Booking.booked_at.desc()).all(),
                           status=status, event_id=event_id,
                           events=Event.query.order_by(Event.title).all())


@admin_bp.route("/check-in", methods=["GET", "POST"])
@admin_required
def check_in_view():
    ticket, code = None, ""
    if request.method == "POST":
        code = (request.form.get("ticket_code") or "").strip().upper()
        try:
            ticket = check_in(code)
        except BookingError as exc:
            flash(str(exc), "danger")
        else:
            flash(f"Ticket {ticket.ticket_code} is valid. Entry allowed.", "success")
    return render_template("admin/check_in.html", ticket=ticket, code=code)


@admin_bp.route("/users")
@admin_required
def users():
    return render_template("admin/users.html", users=User.query.order_by(User.created_at.desc()).all())
