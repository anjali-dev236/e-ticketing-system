"""Server-side input validation.  Every function returns (cleaned_data, errors)."""
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[6-9]\d{9}$")          # Indian 10-digit mobile number
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'-]{1,99}$")


def password_problems(password: str) -> list[str]:
    problems = []
    if len(password) < 8:
        problems.append("at least 8 characters")
    if not re.search(r"[A-Z]", password):
        problems.append("an uppercase letter")
    if not re.search(r"[a-z]", password):
        problems.append("a lowercase letter")
    if not re.search(r"\d", password):
        problems.append("a digit")
    if not re.search(r"[^A-Za-z0-9]", password):
        problems.append("a special character")
    return problems


def validate_registration(form) -> tuple[dict, dict]:
    data = {
        "full_name": (form.get("full_name") or "").strip(),
        "email": (form.get("email") or "").strip().lower(),
        "phone": (form.get("phone") or "").strip(),
    }
    password = form.get("password") or ""
    confirm = form.get("confirm_password") or ""
    errors = {}
    if not NAME_RE.match(data["full_name"]):
        errors["full_name"] = "Enter your full name (letters and spaces only)."
    if not EMAIL_RE.match(data["email"]):
        errors["email"] = "Enter a valid email address."
    if not PHONE_RE.match(data["phone"]):
        errors["phone"] = "Enter a valid 10-digit mobile number."
    problems = password_problems(password)
    if problems:
        errors["password"] = "Password needs " + ", ".join(problems) + "."
    elif password != confirm:
        errors["confirm_password"] = "Passwords do not match."
    data["password"] = password
    return data, errors


def _parse_dt(raw: str):
    try:
        return datetime.strptime(raw, "%Y-%m-%dT%H:%M")
    except (TypeError, ValueError):
        return None


def validate_event(form, valid_category_ids, valid_venue_ids, is_new=True) -> tuple[dict, dict]:
    """Validate the admin event form, including up to three ticket-type rows."""
    errors = {}
    data = {
        "title": (form.get("title") or "").strip(),
        "description": (form.get("description") or "").strip(),
        "status": form.get("status") or "Scheduled",
    }
    if not 3 <= len(data["title"]) <= 150:
        errors["title"] = "Title must be 3-150 characters."
    if len(data["description"]) < 20:
        errors["description"] = "Description must be at least 20 characters."
    try:
        data["category_id"] = int(form.get("category_id", ""))
        if data["category_id"] not in valid_category_ids:
            raise ValueError
    except ValueError:
        errors["category_id"] = "Choose a category."
    try:
        data["venue_id"] = int(form.get("venue_id", ""))
        if data["venue_id"] not in valid_venue_ids:
            raise ValueError
    except ValueError:
        errors["venue_id"] = "Choose a venue."
    if data["status"] not in ("Scheduled", "Completed"):   # cancelling uses its own action
        errors["status"] = "Invalid status."

    data["start_datetime"] = _parse_dt(form.get("start_datetime"))
    data["end_datetime"] = _parse_dt(form.get("end_datetime"))
    if data["start_datetime"] is None:
        errors["start_datetime"] = "Enter a valid start date and time."
    elif is_new and data["start_datetime"] <= datetime.now():
        errors["start_datetime"] = "Start must be in the future."
    if data["end_datetime"] is None:
        errors["end_datetime"] = "Enter a valid end date and time."
    elif data["start_datetime"] and data["end_datetime"] <= data["start_datetime"]:
        errors["end_datetime"] = "End must be after the start."

    tiers, names = [], set()
    for i in range(3):
        name = (form.get(f"tier_name_{i}") or "").strip()
        price_raw = (form.get(f"tier_price_{i}") or "").strip()
        qty_raw = (form.get(f"tier_qty_{i}") or "").strip()
        if not (name or price_raw or qty_raw):
            continue
        try:
            price = Decimal(price_raw)
            qty = int(qty_raw)
            if not name or len(name) > 50 or price < 0 or qty <= 0 or name.lower() in names:
                raise ValueError
        except (InvalidOperation, ValueError):
            errors[f"tier_{i}"] = "Each ticket type needs a unique name, a price of 0 or more and a quantity above 0."
            continue
        names.add(name.lower())
        tiers.append({"name": name, "price": price.quantize(Decimal("0.01")), "quantity": qty})
    if not tiers and "tier_0" not in errors:
        errors["tier_0"] = "Add at least one ticket type."
    data["tiers"] = tiers
    return data, errors


def parse_quantities(form, ticket_types, max_total: int) -> tuple[dict, str | None]:
    """Read qty_<ticket_type_id> fields from the booking form."""
    quantities = {}
    for tt in ticket_types:
        raw = (form.get(f"qty_{tt.ticket_type_id}") or "0").strip()
        if not raw.isdigit():
            return {}, "Quantities must be whole numbers."
        if int(raw) > 0:
            quantities[tt.ticket_type_id] = int(raw)
    total = sum(quantities.values())
    if total == 0:
        return {}, "Select at least one ticket."
    if total > max_total:
        return {}, f"You can book at most {max_total} tickets in one booking."
    return quantities, None
