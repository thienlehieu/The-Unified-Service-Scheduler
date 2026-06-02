# Implementation Plan: Appointment Scheduler Backend Service

**Branch**: `001-appointment-scheduler` | **Date**: 2026-06-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-appointment-scheduler/spec.md`

---

## Summary

Build a backend REST API service in Python (FastAPI) that allows customers to book automotive service appointments at dealerships. The service atomically checks ServiceBay and Technician availability using PostgreSQL `SELECT FOR UPDATE SKIP LOCKED` within a single transaction, prevents double-booking under concurrency, and returns a confirmed `Appointment` record on success or a structured rejection with a machine-readable error code on failure. The architecture follows Clean Architecture principles with strict layer separation: Domain → Repository (Protocol) → Use Case → Presentation.

---

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: FastAPI 0.111+, Uvicorn 0.29+, SQLAlchemy 2.0+ (async), asyncpg 0.29+, Pydantic v2, pydantic-settings 2.x, redis[asyncio] 5.x, Alembic 1.13+

**Storage**: PostgreSQL 16 (primary persistence), Redis 7 (reference-data cache)

**Testing**: pytest 8.x, pytest-asyncio 0.23+, httpx 0.27+ (ASGITransport), testcontainers 4.x

**Target Platform**: Linux container (Docker, multi-stage Dockerfile)

**Project Type**: Backend REST API service

**Performance Goals**: p95 ≤ 200 ms GET endpoints; p95 ≤ 500 ms POST /appointments; ≥ 500 concurrent booking requests without data corruption

**Constraints**: Zero double-bookings under any concurrency scenario; atomic availability check + reservation in a single DB transaction; ≥ 90% test coverage on domain and use-case layers

**Scale/Scope**: Single service, single region, v1; designed for horizontal scaling behind a load balancer

---

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Code Quality | ✅ PASS | Clean Architecture enforces single-responsibility; complexity limit of 10 enforced by `ruff`; all public APIs typed |
| II. Test-First Development | ✅ PASS | TDD workflow in task ordering: write failing tests first (FakeRepository), then implement |
| III. Testing Standards | ✅ PASS | Unit (FakeRepository, no infra), Integration (testcontainers PostgreSQL/Redis), E2E (httpx + ASGI), performance test for concurrency; ≥ 90% coverage target |
| IV. Data Consistency | ✅ PASS | `SELECT FOR UPDATE SKIP LOCKED` inside explicit transaction; `version` optimistic-lock field on Appointment; Alembic backward-compatible migrations; integer primary keys across persisted entities |
| V. Performance Requirements | ✅ PASS | Redis cache for ServiceType/Dealership reference data; partial indexes on `appointments` for overlap queries; no N+1 (explicit joins); async SQLAlchemy avoids thread blocking |

**Constitution Check result**: ✅ ALL GATES PASS — no violations, no complexity justification required.

---

## Project Structure

### Documentation (this feature)

```text
specs/001-appointment-scheduler/
├── plan.md              ← This file (/speckit.plan output)
├── research.md          ← Phase 0: technology decisions
├── data-model.md        ← Phase 1: entities, indexes, validation rules
├── quickstart.md        ← Phase 1: local dev setup and commands
├── contracts/
│   └── api-contract.md  ← Phase 1: REST endpoint schemas
└── tasks.md             ← Phase 2 (/speckit.tasks — not yet created)
```

### Source Code (repository root)

```text
The-Unified-Service-Scheduler/
├── main.py                              # FastAPI app entry point
├── pyproject.toml                       # Project metadata + dependencies
├── Dockerfile                           # Multi-stage: base → dev → prod
├── docker-compose.yml                   # app, postgres, redis, migrate services
├── .env.example                         # Environment variable template
│
├── alembic/
│   ├── env.py                           # Async Alembic env config
│   ├── alembic.ini
│   └── versions/                        # Auto-generated migration scripts
│
└── src/
    ├── __init__.py
    ├── bootstrap.py                     # factory: bootstrap() → AppointmentUseCases
    │                                    # Wires PostgresRepository → use cases
    │                                    # Wires SubscriptionService to effects
    │
    ├── config.py                        # pydantic-settings Settings class
    │
    ├── domains/                         # Pure Python domain entities (no ORM, no FastAPI)
    │   ├── __init__.py
    │   ├── appointment.py               # @dataclass Appointment
    │   ├── service_bay.py               # @dataclass ServiceBay
    │   ├── service_type.py              # @dataclass ServiceType
    │   ├── technician.py                # @dataclass Technician
    │   ├── vehicle.py                   # @dataclass Vehicle
    │   └── dealership.py               # @dataclass Dealership
    │
    ├── models/                          # SQLAlchemy 2.x ORM mapped classes
    │   ├── __init__.py                  # Base, metadata
    │   ├── appointment.py               # AppointmentModel: from_domain/to_domain/from_stream_dict
    │   ├── service_bay.py
    │   ├── service_type.py
    │   ├── technician.py
    │   ├── vehicle.py
    │   └── dealership.py
    │
    ├── application/
    │   ├── __init__.py
    │   └── use_cases/
    │       ├── __init__.py
    │       ├── BookAppointment.py       # Core: validate → lock → reserve → persist → publish
    │       └── GetAppointment.py        # Retrieve by ID, enforce customer ownership
    │
    ├── errors/
    │   ├── __init__.py
    │   └── booking.py                   # BookingErrorCode(DescribedStrEnum) — all error codes
    │
    ├── repository/
    │   ├── __init__.py                  # re-export AbstractAppointmentRepository,
    │   │                                #   PostgresAppointmentRepository, FakeAppointmentRepository
    │   ├── abstract.py                  # typing.Protocol: AppointmentRepository
    │   ├── postgres.py                  # SELECT FOR UPDATE SKIP LOCKED, Redis cache
    │   └── fake.py                      # In-memory dict, no infra needed in unit tests
    │
    ├── subscriptions/
    │   ├── __init__.py
    │   ├── bootstrap.py                 # Register effects with SubscriptionService
    │   ├── service.py                   # SubscriptionService[T]: dispatch(event) → effects
    │   └── effects/
    │       └── notify_booking_confirmed.py  # Logs confirmation; stub for SMS/email/webhook
    │
    ├── presentation/
    │   ├── __init__.py
    │   ├── inputs.py                    # Pydantic v2 BookAppointmentInput, validated request models
    │   ├── views/
    │   │   ├── __init__.py
    │   │   └── appointment.py           # AppointmentView: domain → JSON response shape
    │   └── routes/
    │       ├── __init__.py
    │       └── appointments.py          # APIRouter: POST /appointments, GET /appointments/{id}
    │
    └── tests/
        ├── __init__.py
        ├── conftest.py                  # Shared fixtures: fake repo, async client, DB session
        ├── unit/
        │   ├── __init__.py
        │   ├── use_cases/
        │   │   ├── test_book_appointment.py   # All FR-001–FR-009, all rejection codes
        │   │   └── test_get_appointment.py    # FR-010, ownership enforcement
        │   └── domains/
        │       └── test_appointment.py        # Domain entity validation rules
        ├── integration/
        │   ├── __init__.py
        │   ├── test_repository.py             # Real PostgreSQL via testcontainers
        │   └── test_booking_concurrency.py    # Concurrent bookings → zero double-booking
        └── e2e/
            ├── __init__.py
            └── test_appointments_api.py       # httpx + ASGITransport, full stack
```

**Structure Decision**: Single-project Python package (`src/` layout) following Clean Architecture. The `src/` layout isolates source from tests and infra config. No frontend — backend API only. Repository pattern isolates PostgreSQL behind a `typing.Protocol` so use cases are testable with `FakeAppointmentRepository` (no DB). Docker Compose provides a complete local environment.

---

## Design Decisions

### Atomic Reservation Pattern

```
BookAppointment use case:
  1. Validate inputs (start_time future? entities exist? vehicle belongs to customer?)
  2. Open DB transaction
  3. SELECT service_bay FOR UPDATE SKIP LOCKED (WHERE no overlap with CONFIRMED appointments)
  4. SELECT technician FOR UPDATE SKIP LOCKED (WHERE qualified AND no overlap)
  5. If either empty → ROLLBACK → return BookingErrorCode
  6. INSERT Appointment row (with service_bay.id, technician.id, computed end_time)
  7. COMMIT → locks released atomically with the insert
  8. Publish AppointmentConfirmed event → SubscriptionService dispatches effects
```

### Dependency Injection Flow

```
FastAPI route
  └─ Depends(get_use_cases)
       └─ bootstrap()
            ├─ PostgresAppointmentRepository(session, redis_client)
            └─ AppointmentUseCases(repository=repo, subscription_service=sub_svc)
```

Unit tests replace step 2 with `FakeAppointmentRepository` — no Depends override needed, use cases are constructed directly.

### Cache-Aside Pattern (ServiceType, Dealership)

```
repo.get_service_type(id):
  1. Try Redis GET "service_type:{id}"
  2. Hit → deserialize → return
  3. Miss → SELECT FROM service_types WHERE id = :id
  4. Serialize → Redis SETEX "service_type:{id}" 300
  5. Return
```

---

## Concurrency Safety

The PostgreSQL `SELECT FOR UPDATE SKIP LOCKED` guarantee:

- **T1** and **T2** both request the only free ServiceBay (row R):
  - T1 acquires lock on R first → T2's query skips R (`SKIP LOCKED`) → T2 sees empty result set → T2 rejects
  - T1 inserts Appointment → COMMIT
- No retry loop, no phantom reads, no lost update. Provable by PostgreSQL's MVCC + row-level lock semantics.

---

## Performance Architecture

| Concern | Mechanism |
|---------|-----------|
| Reference data reads | Redis cache (ServiceType, Dealership), TTL 300 s |
| Availability query speed | Partial B-tree indexes on `appointments` for `status='CONFIRMED'` overlap queries |
| No N+1 queries | Eager loading of ServiceBay/Technician in single locked query |
| Non-blocking I/O | `AsyncSession` + asyncpg — no thread blocking under concurrency |
| Connection pooling | `pool_size=10, max_overflow=20` per instance |
| Horizontal scaling | Stateless app containers behind load balancer |

---

## Phase 0 Research Output

All unknowns resolved. See [research.md](research.md) for full decision rationale on:
- Atomic reservation via `SELECT FOR UPDATE SKIP LOCKED`
- SQLAlchemy 2.x async patterns
- Clean Architecture + FastAPI DI
- Redis cache-aside for reference data
- In-process `SubscriptionService` for post-commit effects
- Dependency versions
- Multi-stage Dockerfile + docker-compose

---

## Phase 1 Design Artifacts

| Artifact | Location | Status |
|----------|----------|--------|
| Data model | [data-model.md](data-model.md) | ✅ Complete |
| API contract | [contracts/api-contract.md](contracts/api-contract.md) | ✅ Complete |
| Quickstart | [quickstart.md](quickstart.md) | ✅ Complete |

---

## Constitution Check (Post-Design Re-evaluation)

| Principle | Post-Design Status | Notes |
|-----------|-------------------|-------|
| I. Code Quality | ✅ PASS | 4-layer architecture enforces single responsibility; ORM models have no business logic |
| II. Test-First | ✅ PASS | FakeRepository enables TDD without DB; tasks will be ordered test-first |
| III. Testing | ✅ PASS | Unit (FakeRepository), Integration (testcontainers), E2E (httpx), Concurrency (test_booking_concurrency.py) |
| IV. Data Consistency | ✅ PASS | `version` field on Appointment; SELECT FOR UPDATE for booking; Alembic migrations; integer primary keys across persisted entities |
| V. Performance | ✅ PASS | 6 partial/composite indexes defined; Redis cache designed; async throughout; no N+1 patterns |

**Post-design gate result**: ✅ ALL GATES PASS

---

## Next Step

Run `/speckit.tasks` to generate the ordered, dependency-aware task list for implementation.
