# Ticketly API

Small Django REST Framework API for ticket management with JWT auth and PostgreSQL.

## Setup

1. Create and activate a Python 3.11+ virtualenv.
2. Install dependencies: `pip install -r requirements.txt`.
3. Copy environment template: `cp .env.example .env` and adjust secrets and database settings.
4. Run migrations:
   ```bash
   python manage.py makemigrations tickets
   python manage.py migrate
   ```
5. Start the server: `python manage.py runserver`.

API schema is available at `GET /api/schema/`, with interactive Swagger UI at `/api/docs/` and ReDoc at `/api/redoc/`.

## API Docs

- Visit `http://localhost:8000/api/docs/` for Swagger UI once the dev server is running.
- Use the green **Authorize** button to paste your JWT access token in the `Bearer <token>` format.
- Schema-only view: `GET /api/schema/` (OpenAPI JSON).
- Alternative documentation: `http://localhost:8000/api/redoc/`.

## Auth

- Register: `POST /api/v1/auth/register` with `{ "email": "user@example.com", "password": "password" }`.
- Login: `POST /api/v1/auth/login` with email/password to receive `access` and `refresh` tokens.
- Refresh: `POST /api/v1/auth/refresh` with `{ "refresh": "token" }`.
- Current user: `GET /api/v1/auth/me` with `Authorization: Bearer <access>` header.

All endpoints require the `Authorization: Bearer <token>` header unless stated otherwise.

## Tickets

Key endpoints under `/api/v1/`:

- `GET /tickets` — list visible tickets (customers see their own).
- `POST /tickets` — create a ticket.
- `GET /tickets/{id}` — retrieve a ticket.
- `PATCH /tickets/{id}` — update ticket details (customers only while open).
- `POST /tickets/{id}/assign` — assign tickets (agents/admins).
- `POST /tickets/{id}/status` — transition ticket status following workflow.
- `GET|POST /tickets/{id}/comments` — list/add comments; internal comments hidden from customers.

Run tests with `python manage.py test`.

## Docker

1. Ensure `.env` is configured with matching Postgres credentials (defaults already align with `docker-compose.yml`).
2. Build and start services: `docker compose up --build`.
3. The API is available at `http://localhost:8000/`; Swagger UI lives at `http://localhost:8000/api/docs/`.
4. Celery worker (`celery-worker`) and beat scheduler (`celery-beat`) are launched automatically to process tasks.
5. To apply migrations manually: `docker compose exec web python manage.py migrate`.
6. Stop containers with `docker compose down` (add `-v` to remove the Postgres volume).

## Celery Tasks

- Configure Redis URLs in `.env` (use `redis://localhost:6379/0` when running everything outside Docker).
- Start a worker: `celery -A ticketly worker --loglevel=info`.
- Start beat scheduler: `celery -A ticketly beat --loglevel=info`.
- Example scheduled task: `tickets.tasks.send_daily_ticket_digest` runs daily at 07:00 server time and logs the count of open tickets.
