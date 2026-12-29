"""Home page."""
from datetime import datetime

from flask import Blueprint, render_template

from ..models import Event

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    upcoming = (Event.query.filter(Event.status == "Scheduled", Event.start_datetime > datetime.now())
                .order_by(Event.start_datetime).limit(6).all())
    return render_template("index.html", events=upcoming)
