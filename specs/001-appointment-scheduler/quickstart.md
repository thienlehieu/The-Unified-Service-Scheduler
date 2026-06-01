# Quickstart: Appointment Scheduler Backend Service

**Date**: 2026-06-01
**Branch**: `001-appointment-scheduler`

---

## Prerequisites

- Docker Desktop ≥ 4.x and Docker Compose v2
- Python 3.12 (for local development without Docker)
- `uv` (recommended) or `pip` for Python dependency management

---

## 1. Clone and configure environment

```bash
git clone <repo-url>
cd The-Unified-Service-Scheduler

# Copy environment template
cp .env.example .env
```

Edit `.env` — minimum required values:

```bash
# Database
DATABASE_URL=postgresql+asyncpg://scheduler:scheduler@localhost:5432/scheduler

# Redis
REDIS_URL=redis://localhost:6379/0

# App
APP_ENV=development
APP_SECRET_KEY=change-me-in-production
```

---

## 2. Start all services with Docker Compose

```bash
docker compose up --build
```

This starts:
- **`app`** — FastAPI service on `http://localhost:8000` (hot reload enabled)
- **`postgres`** — PostgreSQL 16 on port `5432`
- **`redis`** — Redis 7 on port `6379`
- **`migrate`** — Alembic upgrade (runs once, applies all pending migrations)

Wait for `app` to log `Application startup complete.` before sending requests.

---

## 3. Verify the service is running

```bash
curl http://localhost:8000/health
# → {"status": "ok"}
```

Interactive API docs: http://localhost:8000/docs (Swagger UI)

---

## 4. Book an appointment (example request)

```bash
curl -X POST http://localhost:8000/api/v1/appointments \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your-jwt>" \
  -d '{
    "vehicle_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "service_type_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
    "dealership_id": "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11",
    "requested_start_time": "2026-06-15T09:00:00Z"
  }'
```

**Success (201 Created)**:
```json
{
  "id": "b5a8d0f0-4e2a-4f19-8ad3-c5bc6a234567",
  "status": "CONFIRMED",
  "service_bay_id": "...",
  "technician_id": "...",
  "start_time": "2026-06-15T09:00:00Z",
  "end_time": "2026-06-15T09:30:00Z",
  ...
}
```

**Conflict (409)**:
```json
{
  "error_code": "NO_AVAILABLE_TECHNICIAN",
  "message": "No qualified technician is available for the requested time window.",
  "details": {}
}
```

---

## 5. Retrieve an appointment

```bash
curl http://localhost:8000/api/v1/appointments/b5a8d0f0-4e2a-4f19-8ad3-c5bc6a234567 \
  -H "Authorization: Bearer <your-jwt>"
```

---

## 6. Run the tests

### Unit tests (no infrastructure required)

```bash
# Install dependencies
uv sync --group dev

# Run unit tests only (uses FakeRepository, no DB/Redis)
pytest src/tests/unit/ -v
```

### Integration tests (requires Docker)

```bash
# Integration tests spin up containers via testcontainers
pytest src/tests/integration/ -v
```

### All tests

```bash
pytest src/tests/ -v --cov=src --cov-report=term-missing
```

Expected coverage: ≥ 90% on `src/application/` and `src/domains/` layers.

---

## 7. Apply database migrations

```bash
# Inside Docker
docker compose run --rm migrate

# Or locally (with DATABASE_URL set)
alembic upgrade head
```

### Create a new migration

```bash
alembic revision --autogenerate -m "describe_the_change"
# Review the generated file in alembic/versions/ before applying
alembic upgrade head
```

---

## 8. Project structure (source layout)

```
src/
├── __init__.py
├── bootstrap.py                         # factory: bootstrap() → AppointmentUseCases
├── domains/
│   ├── appointment.py                   # Appointment domain entity
│   ├── service_bay.py
│   ├── service_type.py
│   ├── technician.py
│   ├── vehicle.py
│   └── dealership.py
├── models/                              # SQLAlchemy ORM models
│   ├── appointment.py                   # from_domain / to_domain / from_stream_dict
│   ├── service_bay.py
│   ├── service_type.py
│   ├── technician.py
│   ├── vehicle.py
│   └── dealership.py
├── application/
│   └── use_cases/
│       ├── BookAppointment.py           # Atomic availability check + reservation
│       └── GetAppointment.py           # Retrieval by ID
├── errors/
│   └── booking.py                       # BookingErrorCode(DescribedStrEnum)
├── repository/
│   ├── __init__.py                      # re-export Abstract / Postgres / Fake
│   ├── abstract.py                      # typing.Protocol interface
│   ├── postgres.py                      # PostgreSQL + Redis cache implementation
│   └── fake.py                          # In-memory fake for unit tests
├── subscriptions/
│   ├── bootstrap.py
│   ├── service.py                       # SubscriptionService[Appointment]
│   └── effects/
│       └── notify_booking_confirmed.py  # Logs + stub for downstream notifications
├── presentation/
│   ├── inputs.py                        # Pydantic v2 request models
│   ├── views/
│   │   └── appointment.py              # AppointmentView response serialization
│   └── routes/
│       └── appointments.py             # /api/v1/appointments router
└── tests/
    ├── conftest.py
    ├── unit/
    │   ├── use_cases/
    │   │   ├── test_book_appointment.py
    │   │   └── test_get_appointment.py
    │   └── domains/
    │       └── test_appointment.py
    ├── integration/
    │   ├── test_repository.py
    │   └── test_booking_concurrency.py
    └── e2e/
        └── test_appointments_api.py

# Repository root extras
main.py                                  # FastAPI app entrypoint
pyproject.toml
Dockerfile
docker-compose.yml
.env.example
alembic/
├── env.py
└── versions/
```

---

## 9. Key development commands

| Command | Purpose |
|---------|---------|
| `docker compose up --build` | Start full stack with hot reload |
| `docker compose down -v` | Stop and remove volumes |
| `pytest src/tests/unit/` | Unit tests (no infra) |
| `pytest src/tests/` | All tests (requires Docker) |
| `alembic upgrade head` | Apply pending DB migrations |
| `alembic revision --autogenerate -m "..."` | Generate migration from model diff |
| `uv sync --group dev` | Install all dev dependencies |
| `ruff check src/` | Lint |
| `mypy src/` | Type check |

---

## 10. Environment variable reference

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DATABASE_URL` | Yes | — | Async PostgreSQL URL (`postgresql+asyncpg://...`) |
| `REDIS_URL` | Yes | — | Redis connection URL |
| `APP_ENV` | No | `production` | `development` enables debug logging and Swagger |
| `APP_SECRET_KEY` | Yes | — | Used for JWT validation middleware |
| `DB_POOL_SIZE` | No | `10` | SQLAlchemy connection pool size |
| `DB_MAX_OVERFLOW` | No | `20` | SQLAlchemy max overflow connections |
| `CACHE_TTL_SECONDS` | No | `300` | Redis TTL for reference data cache |
| `LOG_LEVEL` | No | `INFO` | Python logging level |
