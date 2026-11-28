# Event Registration System

A full-stack Django web application where users browse events, register, and manage their registrations, with a REST API and Django Admin for organisers.

**Code Alpha Internship, Task 2**
Designed and Developed by **Rushikesh Ghodke**, IICT, JNEC, MGM University, Chhatrapati Sambhajinagar, Maharashtra

## Features

- Registration, login and logout with Django's built-in auth and password validation
- Upcoming events list, event details, search by name, filter by category, live seat availability
- One-click registration with validation (name, email, phone), confirmation page and cancellation
- Blocks registration after the deadline, when the event is full, after the event starts, and for duplicates (database unique constraint plus service check)
- Seat counts stay correct under concurrent requests (`transaction.atomic` + `select_for_update`); `available_seats` is always derived from confirmed registrations, so edits made in Django Admin stay consistent
- User dashboard: total, upcoming, completed and cancelled registrations
- Django Admin: add/edit/delete events, manage capacity, search and filter registrations by event and status
- REST API (JSON) with proper status codes; users can never see or cancel another user's registration
- Custom 404 page, CSRF protection, hashed passwords, HTTPS hardening on Render
- Developer credit footer on every page

## Technology stack

Python 3.12, Django, Django REST Framework, PostgreSQL (production) / SQLite (local), HTML5, CSS3, JavaScript, Gunicorn, WhiteNoise, Render. (Custom CSS is used instead of Bootstrap.)

## Folder structure

```
event-registration-system/
├── manage.py  requirements.txt  Procfile  render.yaml  .env.example  .gitignore  README.md
├── config/            settings.py, urls.py, wsgi.py, asgi.py
├── accounts/          signup form/view, login/logout URLs, tests
├── events/            models, services (transactions), forms, views, admin, urls, tests
│   ├── management/commands/seed_events.py
│   └── migrations/
├── api/               DRF serializers, views, urls, tests
├── templates/         base, home, events/*, registration/login, accounts/signup, 404, partials/
└── static/            css/style.css, js/main.js
```

## Local setup (one step at a time)

```bash
# 1. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your environment file
copy .env.example .env         # Windows
cp .env.example .env           # macOS / Linux
# Optional: put a real key in SECRET_KEY (command is in .env.example)

# 4. Create the database tables
python manage.py migrate

# 5. Load sample events (safe to run again, never duplicates)
python manage.py seed_events

# 6. Create an admin account
python manage.py createsuperuser

# 7. Run the server
python manage.py runserver
```

Open http://127.0.0.1:8000/ (site) and http://127.0.0.1:8000/admin/ (admin).
Leave `DATABASE_URL` empty to use SQLite. To use local PostgreSQL set `DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME`.

### Run tests

```bash
python manage.py check
python manage.py test
```

## Admin

Log in at `/admin/` with the superuser. Staff-only: non-staff users are redirected to the admin login. Events show `available_seats` (read-only, calculated); change **Maximum participants** to manage capacity. It cannot be set below the current confirmed registrations.

## API

Base path `/api/`. Responses are JSON. Authentication: browser session (log in on the site) or HTTP Basic auth. Session-authenticated POSTs need the CSRF token.

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/api/events/` | Public | List all events |
| GET | `/api/events/<id>/` | Public | Event details (404 if missing) |
| POST | `/api/register/` | Required | Body: `event`, `full_name`, `email`, `phone`. 201 created, 400 invalid/closed, 404 no event, 409 duplicate or full |
| GET | `/api/my-registrations/` | Required | Only the logged-in user's registrations |
| POST | `/api/cancel/<registration_id>/` | Required | Cancel own registration. 404 if it isn't yours |
| GET | `/api/health/` | Public | `{"status":"ok","database":"ok"}` or 503 |

Example:

```bash
curl -u asha:PASSWORD -H "Content-Type: application/json" \
  -d '{"event":1,"full_name":"Asha Patil","email":"asha@example.com","phone":"9876543210"}' \
  http://127.0.0.1:8000/api/register/
```

## Upload to GitHub

```bash
git init
git add .
git commit -m "Event Registration System - Code Alpha Task 2"
git branch -M main
git remote add origin https://github.com/<your-username>/event-registration-system.git
git push -u origin main
```
`.env`, `db.sqlite3` and `staticfiles/` are in `.gitignore`, so no secrets are uploaded.

## Deploy on Render (free)

Everything in `render.yaml` is explicitly on the **free** plan. Nothing paid is selected.

**Option A: Blueprint.** In Render: New → Blueprint → pick your GitHub repo. It creates a free web service and a free PostgreSQL database, wires `DATABASE_URL`, and generates `SECRET_KEY`.

**Option B: manual.**
1. New → PostgreSQL → plan **Free**. Copy the **Internal Database URL**.
2. New → Web Service → connect the repo → Runtime Python → Instance type **Free**.
3. Build command: `pip install -r requirements.txt && python manage.py collectstatic --no-input && python manage.py migrate --no-input && python manage.py seed_events`
4. Start command: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60`
5. Health check path: `/api/health/`
6. Environment variables:

| Variable | Value |
|---|---|
| `PYTHON_VERSION` | `3.12.3` |
| `DEBUG` | `False` |
| `SECRET_KEY` | long random string (Render "Generate") |
| `DATABASE_URL` | Internal Database URL from step 1 |
| `ALLOWED_HOSTS` | your custom domain, if any (the `onrender.com` host is added automatically) |
| `CSRF_TRUSTED_ORIGINS` | `https://your-custom-domain` if any (onrender.com added automatically) |

After the first deploy, create an admin: Render dashboard → your service → **Shell** → `python manage.py createsuperuser`. (The Shell may not be available on the free plan. If so, run `createsuperuser` on your own computer with `DATABASE_URL` set to the database's **External** URL and `DATABASE_SSL_REQUIRE=True`.)

### Free-tier limitations (as documented by Render when this was written; re-check https://render.com/docs/free)

- The free web service **spins down after 15 minutes idle**; the next request takes about a minute.
- The filesystem is **ephemeral**: SQLite files and uploaded event images are lost on redeploy/restart. Use PostgreSQL (not SQLite) on Render. Seed events use built-in placeholders, so they don't need images.
- Free PostgreSQL is **1 GB and expires 30 days after creation**, with no backups. For a database that doesn't expire, use an external free provider such as Neon and paste its connection string as `DATABASE_URL` with `DATABASE_SSL_REQUIRE=True`.
- 750 free instance hours per month per workspace.

## Known limitations

- Event images uploaded via Admin need persistent storage (S3, Cloudinary, or a paid disk) to survive on Render's free plan.
- No email confirmations are sent.
- Tested locally on SQLite; PostgreSQL support is configured through `DATABASE_URL` but was not run against a live Postgres server here.
