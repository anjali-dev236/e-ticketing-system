r"""
SQLAlchemy ORM models.  They mirror database/schema.sql (MySQL 8) one-to-one.

    users 1--* bookings *--1 events *--1 venues
                  |            |  \--*1 categories
                  |            *
                  |       ticket_types
                  *            |
            booking_items *----/
                  |
    bookings 1--* tickets *--1 ticket_types
"""
from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db

USER_ROLES = ("customer", "admin")
EVENT_STATUSES = ("Scheduled", "Cancelled", "Completed")
BOOKING_STATUSES = ("Confirmed", "Cancelled")
TICKET_STATUSES = ("Valid", "Used", "Cancelled")


class User(db.Model):
    __tablename__ = "users"

    user_id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False, unique=True)
    phone = db.Column(db.String(15), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum(*USER_ROLES, name="user_role"), nullable=False, default="customer")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    bookings = db.relationship("Booking", back_populates="user", lazy="dynamic")

    def set_password(self, raw: str) -> None:
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw: str) -> bool:
        return check_password_hash(self.password_hash, raw)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


class Category(db.Model):
    __tablename__ = "categories"

    category_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)

    events = db.relationship("Event", back_populates="category", lazy="dynamic")


class Venue(db.Model):
    __tablename__ = "venues"

    venue_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(60), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)

    events = db.relationship("Event", back_populates="venue", lazy="dynamic")

    __table_args__ = (db.CheckConstraint("capacity > 0", name="chk_venue_capacity"),)


class Event(db.Model):
    __tablename__ = "events"

    event_id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.category_id"), nullable=False)
    venue_id = db.Column(db.Integer, db.ForeignKey("venues.venue_id"), nullable=False)
    start_datetime = db.Column(db.DateTime, nullable=False)
    end_datetime = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.Enum(*EVENT_STATUSES, name="event_status"), nullable=False, default="Scheduled")
    created_by = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    category = db.relationship("Category", back_populates="events")
    venue = db.relationship("Venue", back_populates="events")
    ticket_types = db.relationship("TicketType", back_populates="event", cascade="all, delete-orphan",
                                   order_by="TicketType.price")
    bookings = db.relationship("Booking", back_populates="event", lazy="dynamic")

    __table_args__ = (db.CheckConstraint("end_datetime > start_datetime", name="chk_event_dates"),)

    @property
    def tickets_available(self) -> int:
        return sum(t.available_quantity for t in self.ticket_types)

    @property
    def min_price(self):
        return min((t.price for t in self.ticket_types), default=None)

    @property
    def is_bookable(self) -> bool:
        return (self.status == "Scheduled" and self.start_datetime > datetime.now()
                and self.tickets_available > 0)


class TicketType(db.Model):
    __tablename__ = "ticket_types"

    ticket_type_id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.event_id", ondelete="CASCADE"), nullable=False)
    name = db.Column(db.String(50), nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    total_quantity = db.Column(db.Integer, nullable=False)
    available_quantity = db.Column(db.Integer, nullable=False)

    event = db.relationship("Event", back_populates="ticket_types")

    __table_args__ = (
        db.UniqueConstraint("event_id", "name", name="uq_ticket_type_event_name"),
        db.CheckConstraint("price >= 0", name="chk_ticket_price"),
        db.CheckConstraint("total_quantity > 0", name="chk_ticket_total"),
        db.CheckConstraint("available_quantity >= 0 AND available_quantity <= total_quantity",
                           name="chk_ticket_available"),
    )

    @property
    def sold(self) -> int:
        return self.total_quantity - self.available_quantity


class Booking(db.Model):
    __tablename__ = "bookings"

    booking_id = db.Column(db.Integer, primary_key=True)
    booking_ref = db.Column(db.String(12), nullable=False, unique=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey("events.event_id"), nullable=False)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.Enum(*BOOKING_STATUSES, name="booking_status"), nullable=False, default="Confirmed")
    booked_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    cancelled_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", back_populates="bookings")
    event = db.relationship("Event", back_populates="bookings")
    items = db.relationship("BookingItem", back_populates="booking", cascade="all, delete-orphan")
    tickets = db.relationship("Ticket", back_populates="booking", cascade="all, delete-orphan",
                              order_by="Ticket.ticket_id")

    @property
    def ticket_count(self) -> int:
        return sum(i.quantity for i in self.items)

    @property
    def can_cancel(self) -> bool:
        return self.status == "Confirmed" and self.event.start_datetime > datetime.now()


class BookingItem(db.Model):
    __tablename__ = "booking_items"

    item_id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.booking_id", ondelete="CASCADE"), nullable=False)
    ticket_type_id = db.Column(db.Integer, db.ForeignKey("ticket_types.ticket_type_id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)

    booking = db.relationship("Booking", back_populates="items")
    ticket_type = db.relationship("TicketType")

    __table_args__ = (db.CheckConstraint("quantity > 0", name="chk_item_quantity"),)

    @property
    def subtotal(self):
        return self.unit_price * self.quantity


class Ticket(db.Model):
    __tablename__ = "tickets"

    ticket_id = db.Column(db.Integer, primary_key=True)
    ticket_code = db.Column(db.String(16), nullable=False, unique=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.booking_id", ondelete="CASCADE"), nullable=False)
    ticket_type_id = db.Column(db.Integer, db.ForeignKey("ticket_types.ticket_type_id"), nullable=False)
    status = db.Column(db.Enum(*TICKET_STATUSES, name="ticket_status"), nullable=False, default="Valid")
    checked_in_at = db.Column(db.DateTime, nullable=True)

    booking = db.relationship("Booking", back_populates="tickets")
    ticket_type = db.relationship("TicketType")
