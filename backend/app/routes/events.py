"""Public event browsing and search."""
from flask import Blueprint, abort, current_app, render_template, request

from ..extensions import db
from ..models import Event
from ..services import event_service

events_bp = Blueprint("events", __name__, url_prefix="/events")


@events_bp.route("/")
def list_events():
    q = (request.args.get("q") or "").strip()[:100]
    city = (request.args.get("city") or "").strip()
    category_id = request.args.get("category", type=int)
    page = request.args.get("page", 1, type=int)
    pagination = event_service.search_events(q, category_id, city, page,
                                             current_app.config["EVENTS_PER_PAGE"])
    return render_template("events/list.html", pagination=pagination, q=q, city=city,
                           category_id=category_id, categories=event_service.categories(),
                           cities=event_service.cities())


@events_bp.route("/<int:event_id>")
def detail(event_id):
    event = db.session.get(Event, event_id) or abort(404)
    return render_template("events/detail.html", event=event,
                           max_tickets=current_app.config["MAX_TICKETS_PER_BOOKING"])
