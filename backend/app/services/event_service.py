"""Event search and admin create/update logic."""
from datetime import datetime

from sqlalchemy import func, or_

from ..extensions import db
from ..models import Booking, Category, Event, Ticket, TicketType, User, Venue


def search_events(q="", category_id=None, city="", page=1, per_page=9):
    """Upcoming scheduled events, filtered by keyword / category / city, soonest first."""
    query = (Event.query.join(Venue)
             .filter(Event.status == "Scheduled", Event.start_datetime > datetime.now()))
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Event.title.ilike(like), Event.description.ilike(like),
                                 Venue.name.ilike(like)))
    if category_id:
        query = query.filter(Event.category_id == category_id)
    if city:
        query = query.filter(Venue.city == city)
    return query.order_by(Event.start_datetime).paginate(page=page, per_page=per_page, error_out=False)


def cities() -> list[str]:
    return [c for (c,) in db.session.query(Venue.city).distinct().order_by(Venue.city)]


def save_event(data: dict, admin: User, event: Event | None = None) -> Event:
    """Create a new event or update an existing one with its ticket types.

    For an existing event, a ticket type's total may not drop below the
    number already sold, and a sold ticket type cannot be removed.
    """
    is_new = event is None
    if is_new:
        event = Event(created_by=admin.user_id)
        db.session.add(event)
    for field in ("title", "description", "category_id", "venue_id",
                  "start_datetime", "end_datetime", "status"):
        setattr(event, field, data[field])

    existing = {t.name.lower(): t for t in event.ticket_types}
    keep = set()
    for tier in data["tiers"]:
        tt = existing.get(tier["name"].lower())
        if tt is None:
            event.ticket_types.append(TicketType(name=tier["name"], price=tier["price"],
                                                 total_quantity=tier["quantity"],
                                                 available_quantity=tier["quantity"]))
        else:
            if tier["quantity"] < tt.sold:
                db.session.rollback()
                raise ValueError(f"'{tt.name}' already has {tt.sold} ticket(s) sold; "
                                 f"its quantity cannot be lower than that.")
            tt.price = tier["price"]
            tt.available_quantity = tier["quantity"] - tt.sold
            tt.total_quantity = tier["quantity"]
            keep.add(tt.name.lower())
    for name, tt in existing.items():
        if name not in keep:
            if tt.sold:
                db.session.rollback()
                raise ValueError(f"'{tt.name}' has tickets sold and cannot be removed.")
            event.ticket_types.remove(tt)

    venue = db.session.get(Venue, data["venue_id"])
    total = sum(t["quantity"] for t in data["tiers"])
    if venue and total > venue.capacity:
        db.session.rollback()
        raise ValueError(f"Total tickets ({total}) exceed the venue capacity ({venue.capacity}).")
    db.session.commit()
    return event


def dashboard_stats() -> dict:
    confirmed = Booking.query.filter_by(status="Confirmed")
    return {
        "upcoming_events": Event.query.filter(Event.status == "Scheduled",
                                              Event.start_datetime > datetime.now()).count(),
        "total_events": Event.query.count(),
        "customers": User.query.filter_by(role="customer").count(),
        "confirmed_bookings": confirmed.count(),
        "cancelled_bookings": Booking.query.filter_by(status="Cancelled").count(),
        "tickets_sold": Ticket.query.filter(Ticket.status != "Cancelled").count(),
        "checked_in": Ticket.query.filter_by(status="Used").count(),
        "booking_value": db.session.query(func.coalesce(func.sum(Booking.total_amount), 0))
                                   .filter(Booking.status == "Confirmed").scalar(),
    }


def categories():
    return Category.query.order_by(Category.name).all()


def venues():
    return Venue.query.order_by(Venue.name).all()
