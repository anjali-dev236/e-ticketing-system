"""Small read-only JSON API."""
from datetime import datetime

from flask import Blueprint, jsonify
from sqlalchemy import text

from ..extensions import db
from ..models import Event

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        status = "connected"
    except Exception:  # pragma: no cover - only when the database is down
        status = "unavailable"
    return jsonify({"status": "ok", "database": status, "engine": db.engine.url.get_backend_name()})


@api_bp.route("/events")
def events():
    upcoming = (Event.query.filter(Event.status == "Scheduled", Event.start_datetime > datetime.now())
                .order_by(Event.start_datetime).all())
    return jsonify([{
        "event_id": e.event_id, "title": e.title, "category": e.category.name,
        "venue": e.venue.name, "city": e.venue.city,
        "start": e.start_datetime.isoformat(), "end": e.end_datetime.isoformat(),
        "tickets_available": e.tickets_available,
        "ticket_types": [{"name": t.name, "price": float(t.price), "available": t.available_quantity}
                         for t in e.ticket_types],
    } for e in upcoming])
