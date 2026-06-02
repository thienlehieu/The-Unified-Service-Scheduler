# Onboarding

## Prerequisites

Install the following locally:

- Python 3.12 or newer
- Docker Desktop with Docker Compose v2
- `uv` for dependency management

## Environment Setup

Create your local environment file:

```bash
cp .env.example .env
```

Recommended minimum values:

```bash
DATABASE_URL=postgresql+asyncpg://scheduler:scheduler@localhost:5432/scheduler
REDIS_URL=redis://localhost:6379/0
APP_ENV=development
APP_SECRET_KEY=change-me-in-production
```

`APP_ENV=development` is important for local work because it enables:

- Swagger UI at `/docs`
- verbose SQLAlchemy logging
- the temporary `X-Customer-Id` debug identity path

## Run Options

You can run the project in one of two ways:

- full stack with Docker Compose
- manual local app startup with Docker only for infrastructure

Choose one path and stick to it for a given session.

## Option 1: Run with Docker Compose

This option runs the application stack through Compose.

```bash
docker compose up --build
```

Compose is responsible for:

- PostgreSQL
- Redis
- database migration execution
- application startup

Open:

- API docs: `http://localhost:8000/docs`
- health check: `http://localhost:8000/health`

## Option 2: Manual Setup

This option runs PostgreSQL and Redis with Docker, but runs migrations and the FastAPI app manually on your host.

### Step 1: Install dependencies

From the repository root:

```bash
uv sync --extra dev
```

If you want an explicit local virtual environment first:

```bash
uv venv --python 3.12
source .venv/bin/activate
uv sync --extra dev
```

### Step 2: Disable Compose-managed app startup

Before starting Compose in manual mode, comment out the `migrate` and `app` service sections in `docker-compose.yml`.

That leaves Compose responsible only for infrastructure services such as:

- `postgres`
- `redis`

### Step 3: Start infrastructure only

After commenting out those two sections, start Docker Compose:

```bash
docker compose up
```

Make sure PostgreSQL and Redis match the URLs in `.env`.

### Step 4: Apply migrations manually

Run schema and seed migrations:

```bash
alembic upgrade head
```

This project includes:

- the initial schema migration
- a seed migration with baseline reference data

### Step 5: Run the app manually

Start the API locally:

```bash
uv run uvicorn main:app --host 127.0.0.1 --port 8000
```

Open:

- API docs: `http://localhost:8000/docs`
- health check: `http://localhost:8000/health`

## Debugging Requests Locally

For local development, the app accepts `X-Customer-Id`.

Example:

```bash
curl -X POST http://localhost:8000/api/v1/appointments \
  -H "Content-Type: application/json" \
  -H "X-Customer-Id: 42" \
  -d '{
    "vehicle_id": 1,
    "dealership_id": 1,
    "service_type_id": 1,
    "requested_start": "2026-06-15T09:00:00Z"
  }'
```

The same header is available in Swagger UI.

## Running Tests

Focused slices:

```bash
uv run pytest src/tests/test_api.py -q --no-cov
uv run pytest src/tests/test_booking_rejections.py -q --no-cov
```

Full suite with coverage:

```bash
uv run pytest
```

If you run a single file without `--no-cov`, the repository coverage gate may fail even when the targeted tests pass.

## Project Layout

High-level structure:

```text
src/
  app.py                  FastAPI app factory
  bootstrap.py            engine/session/redis setup
  application/use_cases/  booking and retrieval workflows
  domains/                pure domain types
  models/                 SQLAlchemy ORM models
  presentation/           routes and schemas
  repository/             abstract + fake + postgres repositories
  tests/                  API, unit, and integration tests
```

## First Things to Read

If you are new to the codebase, read these in order:

1. `docs/architecture.md`
2. `docs/api-reference.md`
3. `src/app.py`
4. `src/presentation/appointments.py`
5. `src/application/use_cases/BookAppointment.py`
6. `src/repository/postgres.py`

## Common Commands

```bash
uv sync --extra dev
docker compose up --build
alembic upgrade head
uv run uvicorn main:app --host 127.0.0.1 --port 8000
uv run pytest src/tests/test_api.py -q --no-cov
uv run pytest src/tests/test_booking_rejections.py -q --no-cov
```