"""
Demo data (fictional events and venues) used for local runs and screenshots.
Dates are relative to "today" so the demo always has upcoming events.

Demo logins (change before any real deployment):
    admin@eticket.local    / Admin@123
    riya.patel@example.com / Customer@123
"""
import os
import secrets
from datetime import datetime, timedelta
from decimal import Decimal

from .extensions import db
from .models import Category, Event, TicketType, User, Venue
from .services.booking_service import create_booking

ADMIN_EMAIL = "admin@eticket.local"
CUSTOMER_PASSWORD = "Customer@123"


def _at(days: int, hour: int, minute: int = 0) -> datetime:
    base = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
    return base + timedelta(days=days)


def _admin_password() -> str:
    """ADMIN_PASSWORD if set; otherwise the demo password locally, or a random one online.

    A public site with no ADMIN_PASSWORD therefore has a locked admin area
    instead of a well-known password.
    """
    configured = os.getenv("ADMIN_PASSWORD")
    if configured:
        return configured
    return secrets.token_urlsafe(32) if os.getenv("FLASK_ENV") == "production" else "Admin@123"


def seed_database() -> None:
    if User.query.first():
        return  # already seeded

    admin = User(full_name="System Administrator", email=ADMIN_EMAIL, phone="9000000001", role="admin")
    admin.set_password(_admin_password())
    customers = []
    for name, email, phone in [("Riya Patel", "riya.patel@example.com", "9876500001"),
                               ("Kabir Mehta", "kabir.mehta@example.com", "9876500002"),
                               ("Sana Shaikh", "sana.shaikh@example.com", "9876500003")]:
        u = User(full_name=name, email=email, phone=phone, role="customer")
        u.set_password(CUSTOMER_PASSWORD)
        customers.append(u)
    db.session.add_all([admin, *customers])

    cats = {n: Category(name=n) for n in ("Music", "Technology", "Comedy", "Sports", "Workshop", "Theatre")}
    db.session.add_all(cats.values())

    venues = {
        "hall": Venue(name="City Convention Hall", address="12 Harbour Road, Fort", city="Mumbai", capacity=800),
        "audi": Venue(name="Lakeside Auditorium", address="5 Lake View Lane, Powai", city="Mumbai", capacity=350),
        "arena": Venue(name="Riverside Sports Arena", address="44 Ring Road, Shivajinagar", city="Pune", capacity=1500),
        "studio": Venue(name="The Black Box Studio", address="9 Park Street, Koregaon Park", city="Pune", capacity=120),
    }
    db.session.add_all(venues.values())
    db.session.flush()

    specs = [
        ("Monsoon Indie Music Night", "Music", "hall", 12, 19, 4,
         "An evening of live performances by independent bands from across the city, "
         "with an open-air food court and merchandise stalls.",
         [("General", "799", 300), ("Gold", "1499", 150), ("VIP", "2999", 50)]),
        ("Cloud & DevOps Summit", "Technology", "audi", 20, 9, 8,
         "A one-day conference on cloud-native architecture, CI/CD pipelines and "
         "site-reliability practices, with talks and hands-on demos.",
         [("Student", "499", 120), ("Professional", "1999", 150)]),
        ("Stand-up Saturday", "Comedy", "studio", 6, 20, 2,
         "Five comedians, one stage. A fast-paced evening of observational stand-up comedy.",
         [("Standard", "599", 100)]),
        ("Inter-College Football Final", "Sports", "arena", 15, 16, 3,
         "The final match of the inter-college football league. Gates open one hour before kick-off.",
         [("East Stand", "199", 600), ("West Stand", "299", 600)]),
        ("Hands-on Pottery Workshop", "Workshop", "studio", 9, 11, 3,
         "A beginner-friendly pottery workshop. All materials are provided; "
         "participants take home their own piece.",
         [("Participant", "1200", 20)]),
        ("Classic Play: The Lighthouse", "Theatre", "audi", 25, 18, 2,
         "A two-act drama staged by a community theatre group, performed in English.",
         [("Balcony", "350", 100), ("Stalls", "650", 200)]),
        ("Retro Film Music Concert", "Music", "hall", 30, 19, 3,
         "An orchestra performs well-known film songs from the 1960s to the 1990s.",
         [("General", "999", 400), ("Premium", "1999", 200)]),
    ]
    events = []
    for title, cat, venue, days, hour, hours, desc, tiers in specs:
        e = Event(title=title, description=desc, category=cats[cat], venue=venues[venue],
                  start_datetime=_at(days, hour), end_datetime=_at(days, hour) + timedelta(hours=hours),
                  status="Scheduled", created_by=admin.user_id)
        for name, price, qty in tiers:
            e.ticket_types.append(TicketType(name=name, price=Decimal(price),
                                             total_quantity=qty, available_quantity=qty))
        events.append(e)
    # A past, completed event (for history / reports).
    past = Event(title="Spring Coding Bootcamp", category=cats["Technology"], venue=venues["audi"],
                 description="A weekend bootcamp on Python and web development fundamentals.",
                 start_datetime=_at(-20, 10), end_datetime=_at(-20, 17), status="Completed",
                 created_by=admin.user_id)
    past.ticket_types.append(TicketType(name="Standard", price=Decimal("899"), total_quantity=80,
                                        available_quantity=80))
    db.session.add_all([*events, past])
    db.session.commit()

    # A few demo bookings made through the real booking service.
    t = {e.title: {tt.name: tt.ticket_type_id for tt in e.ticket_types} for e in events}
    riya, kabir, sana = customers
    create_booking(riya, events[0], {t[events[0].title]["Gold"]: 2})
    create_booking(riya, events[1], {t[events[1].title]["Student"]: 1})
    create_booking(kabir, events[0], {t[events[0].title]["General"]: 3, t[events[0].title]["VIP"]: 1})
    create_booking(kabir, events[3], {t[events[3].title]["West Stand"]: 4})
    create_booking(sana, events[2], {t[events[2].title]["Standard"]: 2})
    create_booking(sana, events[4], {t[events[4].title]["Participant"]: 1})
