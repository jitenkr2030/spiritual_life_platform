# Spiritual Life Platform — Django Full-Stack Foundation

A modular Django platform blueprint covering the seven planned releases:
- V1: spiritual tourism, weekend tours, temple directory, customer accounts, bookings
- V2: operators, inventory, trip operations, GPS/driver/tour-manager records
- V3: devotional music, artists, albums, tracks and playlists
- V4: bhajan events, venues, ticket types and ticket records
- V5: community, temples, marketplace and donations
- V6: memberships, loyalty, coupons, AI assistant conversation/recommendation records
- V7: international-ready destinations, configurable operators, APIs and analytics foundation

## Important implementation boundary
This ZIP is a runnable, extensible Django application foundation with database models, Django Admin, public landing pages and REST API endpoints. It is **not** a production-certified travel marketplace and does not contain live commercial credentials or completed third-party integrations. Razorpay, WhatsApp, maps/GPS, live streaming, music licensing, flight/train inventory, AI provider calls, insurance, official temple darshan and external booking systems require provider accounts, contracts, credentials, webhooks, testing and compliance work. Do not advertise guaranteed darshan or live availability unless verified from the relevant provider.

## Requirements
- Python 3.11+ (Python 3.14 may work with compatible current dependencies)
- PostgreSQL recommended for production; SQLite used by default for local development

## Install on Ubuntu / WSL
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip postgresql postgresql-contrib
cd spiritual_life_platform
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python manage.py makemigrations accounts tourism temples music events community marketplace finance operations assistant core
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 0.0.0.0:8000
```
Open http://127.0.0.1:8000/ and admin at http://127.0.0.1:8000/admin/.

## PostgreSQL configuration
Create a database and user, then set DB_NAME, DB_USER, DB_PASSWORD, DB_HOST and DB_PORT in `.env`. Restart the app and run migrations. When DB_NAME is set, PostgreSQL is used; otherwise SQLite is used.

## API endpoints
- `GET /api/status/`
- `/api/destinations/`
- `/api/tour-packages/`
- `/api/departures/`
- `/api/bookings/` (authenticated)
- `/api/temples/`
- `/api/artists/`
- `/api/tracks/`
- `/api/events/`
- `/api/products/`

Browsable API is available through Django REST Framework. Most catalogue endpoints are read-only to anonymous users; authenticated writes are enabled by the starter permission policy. Before public deployment, replace broad model viewsets with role-scoped serializers, object permissions, validation, throttling and audit logging.

## Core workflows represented
1. Admin/operator creates an operator, tour package, destinations and departure.
2. Customer registers/logs in and creates a booking through `/api/bookings/`.
3. Admin manages temples, schedules, artists, licensed tracks, events, ticket types and products.
4. Operator staff records vehicle and trip assignments, boarding records, GPS logs and incidents.
5. Finance staff records payments, refunds, commissions and payouts.
6. Community and marketplace records are managed through the admin and can be expanded into customer-facing workflows.

## Before production
- Implement secure role-based permissions and tenant isolation for operators/organizers/sellers.
- Add atomic seat-locking and booking expiry, idempotent payment webhooks and reconciliation.
- Add passenger PII encryption/retention rules, consent, privacy policy and data deletion workflows.
- Add verified supplier contracts, insurance disclosures, emergency SOPs and vehicle/driver compliance.
- Integrate official booking sources only under authorized agreements.
- Implement music copyright/royalty reporting and takedown process.
- Add automated tests, monitoring, backups, CI/CD, vulnerability scans and load testing.
- Configure HTTPS, secure cookies, production SECRET_KEY, DEBUG=False, allowed hosts and static/media storage.
