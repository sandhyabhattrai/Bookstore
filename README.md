# Bookstore

An online bookstore built for Nepal — browse books and order with Cash on Delivery. Staff manage catalog, categories, and orders from a built-in admin dashboard.

## Who it's for

- **Shoppers** — browse the catalog, add books to a cart, check out in minutes, and track orders from "Pending" to "Delivered".
- **Store admins** — manage books and categories, see sales at a glance, and mark orders delivered.
- **Developers** — a Django codebase with typed frontend flows, Dockerized Postgres/Redis, and automated tests run by CI.

## Feature tour

### Shopping
- Homepage with latest arrivals, paginated catalog, and book detail pages.
- Cart with per-user uniqueness (no duplicates, race-safe) and one-click checkout.
- Orders are **Cash on Delivery** by default, with **eSewa (UAT) and Khalti (sandbox)** test-mode online payments; hCaptcha guards checkout. Production keys swap in via env — see Roadmap.
- "My Orders" with live status badges; exact Decimal pricing (2 × Rs 19.99 = Rs 39.98, always).

### Store admin (`/admin/`)
- Dashboard with real counts: delivered/pending orders, customers, in-stock books, categories, admins.
- Book CRUD with cover uploads (local disk or **S3**), category CRUD with deletion protection — a category with books can't be wiped by accident.
- Order board with staff-only "Mark as Delivered"; customer list with pagination.

### Auth & security
- Site sign-in/sign-up with Django sessions: throttled password login, role-based redirects (shoppers home, staff to dashboard), POST-only logout.
- All destructive actions are POST-only with CSRF; deleting a category with books fails with a clear message instead of cascading.

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Django 5.1 (Python 3.12), three apps: `books`, `accounts`, `userpage` |
| Frontend | Server-rendered templates + Bootstrap 5, crispy-forms, vanilla JS |
| Auth | Django sessions (throttled login) + hCaptcha on checkout |
| Data | Postgres (Docker) with SQLite fallback for local dev |
| Cache/sessions | Redis via `django-redis`, locmem fallback |
| Media | Local `media/` or S3 (`USE_S3=1`) |
| Prod server | Gunicorn + WhiteNoise, `collectstatic` in the Docker build |
| Tests | Django test suite covering auth, catalog, cart, orders, payments and settings |
| CI | GitHub Actions: tests on Linux and Windows, plus a Docker Compose smoke test |

## Quickstart

### Option A — Docker (recommended, full stack)

```bash
cp .env.example .env   # set SECRET_KEY and POSTGRES_PASSWORD
docker compose up --build
```

This starts web (auto-reload dev server), Postgres 16, and Redis 7. Open http://localhost:8000 (or `$WEB_PORT`).

For production serving, remove the `command:` override in `docker-compose.yml` to use Gunicorn.

### Option B — Local Python

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

SQLite is used automatically when `POSTGRES_DB` is unset.

## Configuration (`.env`)

| Key | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Django secret, required when debug is off | built-in key in debug mode only |
| `DEBUG` | Debug mode | off; `manage.py` turns it on when `SECRET_KEY` is unset |
| `ALLOWED_HOSTS` | Host names the site answers to | Compose: `localhost,127.0.0.1` |
| `SERVE_MEDIA` | Let Django serve uploaded covers with debug off (demo only) | Compose: `1` |
| `POSTGRES_DB/USER/PASSWORD/HOST/PORT` | Postgres (compose sets host `db`) | SQLite when `POSTGRES_DB` unset |
| `REDIS_URL` | Redis cache + sessions | locmem |
| `USE_S3`, `AWS_STORAGE_BUCKET_NAME`, `AWS_S3_REGION_NAME`, `AWS_LOCATION` | S3 cover uploads | local `media/` |
| `HCAPTCHA_SITEKEY`, `HCAPTCHA_SECRET` | hCaptcha on checkout | off |

## Project structure

```
accounts/    site auth (throttled login, registration, checkout hCaptcha), auth tests
books/       admin catalog: books/categories CRUD, dashboard, orders, customers
userpage/    storefront: homepage, catalog, cart, orders, deliver flow
bookstore/   settings (env-driven), urls, wsgi
Dockerfile   python runtime (pip, collectstatic, gunicorn)
docker-compose.yml   web + postgres:16-alpine + redis:7-alpine
```

## Demo data

```bash
python manage.py demo_data                              # local
docker compose exec web python manage.py demo_data      # Docker
```

Adds eight books, a buyer (`demo_buyer`) and a staff account (`demo_staff`), both with the password `Demo-pass-123`. The passwords are public, so never run it on a real deployment.

## Testing

```bash
python manage.py test            # full suite (accounts, books, userpage)
python manage.py test accounts   # login, throttling, logout, checkout hCaptcha
```

> Note: the suite targets Python 3.12 (the project's runtime). On Python 3.14, four render-based tests trip over a Django 5.1 test-client incompatibility unrelated to app code.

## Roadmap

- [x] Online payments in test mode (eSewa UAT with public test creds, Khalti sandbox with self-serve test key)
- [ ] Production payments (verified company + live eSewa/Khalti keys via env)
- [ ] Visual restyle (Tailwind) and richer storefront interactivity
- [ ] Order emails/SMS notifications, sales reports, search
- [ ] Production hardening: `CSRF_TRUSTED_ORIGINS`, structured logging, backups

## License

Proprietary — all rights reserved. Contact the maintainer for licensing.
