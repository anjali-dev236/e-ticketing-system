"""Registration, login and logout (one login page for customers and administrators)."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import User
from ..security import login_user, logout_user, safe_next_url
from ..services.validators import validate_registration

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("main.index"))
    form, errors = {}, {}
    if request.method == "POST":
        form, errors = validate_registration(request.form)
        if not errors and User.query.filter_by(email=form["email"]).first():
            errors["email"] = "An account with this email already exists."
        if not errors:
            user = User(full_name=form["full_name"], email=form["email"], phone=form["phone"], role="customer")
            user.set_password(form["password"])
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                errors["email"] = "An account with this email already exists."
            else:
                login_user(user)
                flash("Welcome! Your account has been created.", "success")
                return redirect(url_for("events.list_events"))
        flash("Please correct the highlighted fields.", "danger")
    return render_template("auth/register.html", form=form, errors=errors)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("main.index"))
    email = ""
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user and user.is_active and user.check_password(request.form.get("password") or ""):
            login_user(user)
            flash(f"Welcome back, {user.full_name.split()[0]}!", "success")
            default = "admin.dashboard" if user.is_admin else "bookings.my_bookings"
            return redirect(safe_next_url(default))
        flash("Invalid email or password.", "danger")   # same message for both: no account enumeration
    return render_template("auth/login.html", email=email)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.index"))
