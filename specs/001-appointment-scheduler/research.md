# Research: Appointment Scheduler Backend Service

**Date**: 2026-06-01
**Branch**: `001-appointment-scheduler`
**Phase**: 0 — Unknowns resolved before design begins

---

## 1. Atomic Resource Reservation in PostgreSQL

**Decision**: `SELECT FOR UPDATE SKIP LOCKED` within a single serialized transaction.

**Rationale**:
The booking use case must atomically check and reserve two resources (ServiceBay + Technician) in one database transaction. Using `SELECT FOR UPDATE SKIP LOCKED`:
- Acquires pessimistic row-level locks on candidate resource rows
- `SKIP LOCKED` causes the query to skip rows already locked by a competing transaction, returning only truly free candidates
- If either query returns no rows, the transaction rolls back and returns a rejection
- Commit atomically releases all locks and persists the Appointment row
- No separate lock-management infrastructure required

**How it works for the booking flow**:
```sql
-- Step 1: Find a free ServiceBay for the time window, lock it
SELECT id FROM service_bays
WHERE dealership_id = :dealership_id
  AND id NOT IN (
    SELECT service_bay_id FROM appointments
    WHERE status = 'CONFIRMED'
      AND tsrange(start_time, end_time) && tsrange(:start, :end)
  )
FOR UPDATE SKIP LOCKED
LIMIT 1;

-- Step 2: Find a qualified, free Technician, lock it
SELECT id FROM technicians
WHERE dealership_id = :dealership_id
  AND id IN (SELECT technician_id FROM technician_qualifications WHERE service_type_id = :service_type_id)
  AND id NOT IN (
    SELECT technician_id FROM appointments
    WHERE status = 'CONFIRMED'
      AND tsrange(start_time, end_time) && tsrange(:start, :end)
  )
FOR UPDATE SKIP LOCKED
LIMIT 1;

-- Step 3: If both returned rows, insert Appointment and COMMIT
```

**Alternatives considered**:
- **PostgreSQL Advisory Locks** (`pg_try_advisory_xact_lock`): More granular control but requires managing integer lock keys externally; harder to reason about. Rejected — `SELECT FOR UPDATE` ties locks directly to rows.
- **Redis SETNX distributed lock**: Requires extra infrastructure (Redis for locking), failure modes if Redis is down (blocks bookings), and requires careful TTL management. Rejected in favour of DB-native approach.
- **Optimistic locking (version counters)**: Requires retry logic on conflict; under high contention leads to many failed retries. Rejected — `SKIP LOCKED` is a better fit for "pick any available resource" semantics.

**Index requirements** (prevent table scans inside the FOR UPDATE subquery):
- `appointments(service_bay_id, start_time, end_time)` — partial index on `status = 'CONFIRMED'`
- `appointments(technician_id, start_time, end_time)` — partial index on `status = 'CONFIRMED'`
- `technician_qualifications(technician_id, service_type_id)`
- `service_bays(dealership_id)`
- `technicians(dealership_id)`

---

## 2. SQLAlchemy 2.x Async with FastAPI

**Decision**: `create_async_engine` + `AsyncSession` + `async_sessionmaker` injected via FastAPI `Depends()`.

**Rationale**:
SQLAlchemy 2.x ships first-class async support via `sqlalchemy.ext.asyncio`. This avoids blocking the event loop during I/O-bound database operations, which is critical for FastAPI's async performance. FastAPI's dependency injection system cleanly manages session lifecycle (one session per request, rolled back on error).

**Pattern**:
```python
# src/bootstrap.py
engine = create_async_engine(settings.database_url, pool_size=10, max_overflow=20)
AsyncSessionFactory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# FastAPI dependency
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
```

**`expire_on_commit=False`**: Prevents SQLAlchemy from expiring attributes after commit, which would trigger additional DB round-trips when response serialization accesses domain fields post-commit.

**Alternatives considered**:
- **Synchronous SQLAlchemy with thread pool**: Works but blocks event loop threads; incompatible with async FastAPI endpoints under high concurrency. Rejected.
- **Raw asyncpg**: Faster than SQLAlchemy async, but no ORM mapping or migration tooling. Rejected — development velocity and maintainability matter more than the marginal raw-asyncpg speed gain.

---

## 3. Clean Architecture Layering in FastAPI

**Decision**: Strict four-layer architecture: Domain → Repository (Protocol) → Use Case → Presentation.

**Layer responsibilities**:

| Layer | Directory | Depends on | Framework deps |
|-------|-----------|-----------|----------------|
| Domain | `src/domains/` | Nothing | None |
| Repository | `src/repository/` | Domain | SQLAlchemy (impl only) |
| Use Case | `src/application/use_cases/` | Domain + Repository Protocol | None |
| Presentation | `src/presentation/` | Use Case + Domain | FastAPI, Pydantic |

**Dependency Inversion via `typing.Protocol`**:
Use cases depend on `AbstractAppointmentRepository` (a `Protocol`), not on the SQLAlchemy implementation. This keeps use cases fully testable with `FakeAppointmentRepository` (in-memory dict).

**Bootstrap factory** (`src/bootstrap.py`):
Wires concrete implementations to use cases. FastAPI `Depends()` calls `bootstrap()` which returns typed use-case containers. Swapping PostgreSQL for a test fake requires changing one line in the bootstrap.

**Alternatives considered**:
- **Direct DB access in routes**: Violates separation of concerns; makes unit testing impossible without a real DB. Rejected.
- **Service layer without explicit Repository Protocol**: Use cases would import SQLAlchemy sessions directly, coupling business logic to the ORM. Rejected.

---

## 4. Caching Strategy for Reference Data

**Decision**: Redis cache with TTL-based invalidation for `ServiceType` and `Dealership` reference data.

**Rationale**:
ServiceType (including `duration_minutes`) and Dealership metadata are read on every booking request but change rarely (configuration, not transactional data). Caching them eliminates two DB round-trips per booking request, directly improving p95 latency.

**Cache keys**: `service_type:{uuid}` → serialized JSON, TTL = 300 s  
**Invalidation**: TTL expiry only (v1). A future `CACHE_INVALIDATED` admin event can bust keys explicitly.

**Cache layer placement**: Inside the `PostgresAppointmentRepository` read methods (cache-aside pattern). The `FakeRepository` bypasses caching entirely.

**Alternatives considered**:
- **In-process LRU cache (functools.lru_cache)**: Works for single-instance deployments but stale across instances and across restarts. Rejected in favour of shared Redis.
- **No caching**: Would require two extra SELECT queries per booking, adding ~10–30 ms per request. Rejected — violates performance constitution.

---

## 5. In-Process Subscription / Event Bus

**Decision**: Lightweight synchronous in-process event dispatcher (`SubscriptionService`) for post-commit effects.

**Rationale**:
The spec requires a confirmed Appointment record (FR-006) and structured rejections (FR-007) but does not require async messaging in v1. A simple in-process dispatcher is sufficient for notification side-effects (e.g., log confirmed booking, emit metrics, stub notification hook). A `SubscriptionService[T]` dispatches domain events to registered `SubscriptionEffect[T]` handlers after the repository commits.

**Event emitted**: `AppointmentConfirmed(appointment: Appointment)`  
**Effects registered at boot**: `NotifyBookingConfirmedEffect` (logs + stub for future email/SMS)

**Future upgrade path**: Replace `SubscriptionService` with an outbox-pattern producer → Kafka/SQS consumer without changing use case or domain code. The `subscriptions/` directory isolates this boundary.

**Alternatives considered**:
- **Celery task queue**: More infrastructure, adds broker dependency; overkill for current notification needs. Rejected for v1.
- **FastAPI BackgroundTasks**: Simple but tied to the HTTP request lifecycle; cannot be reused outside request context. Rejected in favour of a standalone subscription service.

---

## 6. Python Version and Core Dependencies

**Decision**:

| Dependency | Version | Purpose |
|------------|---------|---------|
| Python | 3.12 | Latest stable; `match` statements, `tomllib` stdlib |
| FastAPI | 0.111+ | Async web framework; first-class Pydantic v2 support |
| Uvicorn | 0.29+ | ASGI server |
| SQLAlchemy | 2.0+ | Async ORM with `mapped_column` declarative API |
| asyncpg | 0.29+ | Async PostgreSQL driver (used by SQLAlchemy async engine) |
| Alembic | 1.13+ | Schema migrations |
| Pydantic | 2.x | Request/response validation, settings |
| pydantic-settings | 2.x | Environment variable configuration |
| redis[asyncio] | 5.x | Async Redis client for cache |
| pytest | 8.x | Test runner |
| pytest-asyncio | 0.23+ | Async test support |
| httpx | 0.27+ | Async HTTP client for API tests (with ASGI transport) |
| testcontainers | 4.x | PostgreSQL + Redis containers for integration tests |
| alembic | 1.13+ | DB migrations |

---

## 7. Dockerization Strategy

**Decision**: Multi-stage Dockerfile + `docker-compose.yml` for local development.

**Dockerfile stages**:
1. `base` — Python 3.12-slim, system deps (libpq)
2. `dev` — installs dev/test dependencies; mounts source for hot reload
3. `prod` — copies only runtime deps; runs as non-root user; uses Gunicorn + Uvicorn workers

**docker-compose.yml** services:
- `app` — FastAPI service (dev stage, volume mount, hot reload via `--reload`)
- `postgres` — PostgreSQL 16 with health check
- `redis` — Redis 7 with health check
- `migrate` — one-shot Alembic upgrade container (depends_on postgres)

**Environment configuration**: All secrets via environment variables (never committed). `.env.example` documents all required variables.

---

## Summary — All NEEDS CLARIFICATION Resolved

| Unknown | Resolution |
|---------|-----------|
| Atomic reservation mechanism | `SELECT FOR UPDATE SKIP LOCKED` in PostgreSQL transaction |
| ORM async pattern | SQLAlchemy 2.x `AsyncSession` + FastAPI `Depends()` |
| Clean arch + FastAPI DI | `typing.Protocol` repos + `bootstrap()` factory |
| Reference data caching | Redis cache-aside, TTL 300 s |
| Post-booking side effects | In-process `SubscriptionService` dispatcher |
| Python/dependency versions | Python 3.12, FastAPI 0.111+, SQLAlchemy 2.0+, asyncpg |
| Dockerization | Multi-stage Dockerfile + docker-compose (app, postgres, redis, migrate) |
