"""Jinja2 filters and context shared by every template."""
from datetime import datetime


def inr(value) -> str:
    if value is None:
        return "-"
    return f"₹{value:,.2f}"


def dt(value, fmt="%d %b %Y, %I:%M %p") -> str:
    return value.strftime(fmt) if value else "-"


def register(app) -> None:
    app.jinja_env.filters["inr"] = inr
    app.jinja_env.filters["dt"] = dt

    @app.context_processor
    def inject_globals():
        return {"app_name": app.config["APP_NAME"], "now": datetime.now()}
