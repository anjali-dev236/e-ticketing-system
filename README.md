# E-Ticketing System

A web application for browsing events, booking tickets, and managing events and bookings as an administrator.

**Stack:** Python 3.11, Flask 3, Flask-SQLAlchemy, MySQL 8 or SQLite, HTML/CSS/JavaScript (Jinja2), Pytest

All events, venues and customers in the sample data are fictional.

## Run on your computer (Windows PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

In `.env`, uncomment the `DATABASE_URL=sqlite:///eticket_demo.db` line to run without MySQL, then:

```powershell
.\venv\Scripts\python.exe backend\run.py --init-db
.\venv\Scripts\python.exe backend\run.py
```

Open http://127.0.0.1:5000. The local sample logins are listed at the top of `backend/app/seed.py`.

## Tests

```powershell
.\venv\Scripts\python.exe -m pytest
```

## Deploy

`render.yaml` deploys the site on Render's free plan (New > Blueprint > pick this repository). Render asks for `ADMIN_PASSWORD`, the password for the administrator account. The demo data resets whenever the free server restarts.
