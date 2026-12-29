"""Session authentication, role-based access decorators, CSRF protection and security headers."""
import hmac
import secrets
from functools import wraps

from flask import abort, current_app, flash, g, redirect, request, session, url_for

from .extensions import db
from .models import User

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def login_user(user: User) -> None:
    session.clear()                      # new session on login: prevents session fixation
    session["user_id"] = user.user_id
    session.permanent = True


def logout_user() -> None:
    session.clear()


def load_current_user() -> None:
    """before_request: expose the logged-in user (or None) as ``g.user``."""
    g.user = None
    user_id = session.get("user_id")
    if user_id is not None:
        user = db.session.get(User, user_id)
        if user is None or not user.is_active:
            session.clear()
        else:
            g.user = user


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.get("user") is None:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.get("user") is None:
            flash("Please log in as an administrator.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        if not g.user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapper


def safe_next_url(default_endpoint: str) -> str:
    """Allow only same-site relative redirects (blocks open redirects)."""
    target = request.args.get("next") or request.form.get("next")
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for(default_endpoint)


def csrf_token() -> str:
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def csrf_protect() -> None:
    """before_request: reject state-changing requests without a matching token."""
    if not current_app.config.get("CSRF_ENABLED", True) or request.method in SAFE_METHODS:
        return
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
    expected = session.get("_csrf", "")
    if not expected or not hmac.compare_digest(sent, expected):
        abort(400, description="The form has expired. Please refresh the page and try again.")


def add_security_headers(response):
    """after_request: basic browser hardening headers."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response
