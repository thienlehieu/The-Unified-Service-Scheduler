# Tasks: Appointment Scheduler Backend Service

**Branch**: `001-appointment-scheduler` | **Date**: 2026-06-01
**Input**: Design documents from `specs/001-appointment-scheduler/`
**Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

> **TDD MANDATORY** (Constitution Principle II): All test tasks come before their corresponding implementation tasks. Tests MUST be written, reviewed, and confirmed to fail before implementation begins. Red-Green-Refactor cycle is strictly enforced.

---

## Phase 1: Setup

**Purpose**: Project scaffolding, tooling, and container infrastructure.

- [X] T001 Create Python project scaffolding: `pyproject.toml` (Python 3.12, all runtime + dev deps), `src/__init__.py`, and `main.py` skeleton at repository root
- [X] T002 [P] Create multi-stage `Dockerfile` (stages: `base` → `dev` → `prod`) at repository root; prod stage runs as non-root user with Gunicorn + Uvicorn workers
- [X] T003 [P] Create `docker-compose.yml` with four services (`app`, `postgres`, `redis`, `migrate`) including health checks and depends_on ordering at repository root
- [X] T004 [P] Create `.env.example` documenting all required environment variables (`DATABASE_URL`, `REDIS_URL`, `APP_ENV`, `APP_SECRET_KEY`, `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `CACHE_TTL_SECONDS`, `LOG_LEVEL`) at repository root
- [X] T005 [P] Configure `ruff` (linting), `mypy` (type checking), and `pytest` + `pytest-asyncio` (test runner, coverage thresholds ≥90% domain/use-case layers) sections in `pyproject.toml`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure required by ALL user story phases. No user story work begins until this phase is complete.

**⚠️ CRITICAL**: Phases 3, 4, and 5 are blocked until this phase is complete.

- [X] T006 Create `pydantic-settings` `Settings` class loading all env vars with typed fields and defaults in `src/config.py`
- [X] T007 Create `create_async_engine`, `async_sessionmaker`, and `get_db()` FastAPI dependency in `src/bootstrap.py`; configure `pool_size`, `max_overflow`, and `expire_on_commit=False`
- [X] T008 Configure Alembic for async PostgreSQL: set `asyncio` mode in `alembic/env.py`, target `src/models` metadata, and create `alembic.ini` at repository root
- [X] T009 [P] Create SQLAlchemy `Base`, `metadata`, and `__all__` re-export in `src/models/__init__.py`
- [X] T010 [P] Create `BookingErrorCode(DescribedStrEnum)` with all nine error codes (`INVALID_REQUESTED_TIME`, `INSUFFICIENT_AVAILABILITY_WINDOW`, `RESOURCE_NOT_FOUND`, `NO_AVAILABLE_SERVICE_BAY`, `NO_QUALIFIED_TECHNICIAN`, `NO_AVAILABLE_TECHNICIAN`, `NO_RESOURCES_AVAILABLE`, `VALIDATION_ERROR`, `INTERNAL_ERROR`) in `src/errors/booking.py`
- [X] T011 [P] Define `AbstractAppointmentRepository` as a `typing.Protocol` with method signatures for `book_appointment`, `get_by_id`, `get_service_type`, `get_dealership`, `get_vehicle` in `src/repository/abstract.py`
- [X] T012 Create `FakeAppointmentRepository` (in-memory `dict`-backed, no infrastructure) implementing `AbstractAppointmentRepository` in `src/repository/fake.py`
- [X] T013 Create FastAPI app factory in `main.py`: register `/health` endpoint, CORS middleware, global exception handlers skeleton (HTTP 422 + HTTP 500), and mount `/api/v1` router
- [X] T014 Create shared pytest fixtures in `src/tests/conftest.py`: `fake_repo`, `async_client` (httpx `ASGITransport`), test `Settings`, and testcontainers `postgres_url` + `redis_url` session-scoped fixtures

**Checkpoint**: Foundation complete — user story phases may now proceed.

---

## Phase 3: User Story 1 — Book a Service Appointment (Priority: P1) 🎯 MVP

**Goal**: A customer submits a booking request; the system atomically checks ServiceBay and Technician availability using `SELECT FOR UPDATE SKIP LOCKED`, creates a confirmed `Appointment` record on success, and returns a structured response. Zero double-bookings under any concurrency scenario.

**Independent Test**: `POST /api/v1/appointments` with valid data returns `201 CONFIRMED`; concurrent requests for the same slot produce exactly 1 success and N−1 rejections; `FakeAppointmentRepository` unit tests cover all FR-001–FR-009 and FR-011 paths without infrastructure.

### Tests — User Story 1 (write first, confirm failure before T017)

- [X] T015 [P] [US1] Write failing unit tests for `BookAppointment` use case covering: happy path (FR-001, FR-002, FR-006), no ServiceBay (FR-003), no qualified Technician (FR-004), no available Technician (FR-004), past start time (FR-008), unknown resource IDs (FR-009), vehicle belongs to another customer (FR-009), concurrent slot contention (FR-005, FR-011) in `src/tests/unit/use_cases/test_book_appointment.py`
- [X] T016 [P] [US1] Write failing unit tests for `Appointment` domain entity: `calculate_end_time()`, field invariants (start_time must precede end_time), immutable ID in `src/tests/unit/domains/test_appointment.py`

### Implementation — User Story 1

- [X] T017 [P] [US1] Create `Appointment` domain `@dataclass` with all fields (`id`, `customer_id`, `vehicle_id`, `dealership_id`, `service_type_id`, `service_bay_id`, `technician_id`, `start_time`, `end_time`, `status`, `version`, `created_at`, `updated_at`) and `calculate_end_time(duration_minutes)` in `src/domains/appointment.py`
- [X] T018 [P] [US1] Create `ServiceType` domain `@dataclass` (`id`, `name`, `duration_minutes`) in `src/domains/service_type.py`; create `ServiceBay` (`id`, `dealership_id`, `name`, `is_active`) in `src/domains/service_bay.py`
- [X] T019 [P] [US1] Create `Technician` (`id`, `dealership_id`, `name`, `is_active`) in `src/domains/technician.py`; `Vehicle` (`id`, `customer_id`) in `src/domains/vehicle.py`; `Dealership` (`id`, `name`) in `src/domains/dealership.py`
- [X] T020 [US1] Create SQLAlchemy ORM models for all six entities with `from_domain()`, `to_domain()`, and `from_stream_dict()` class methods in `src/models/appointment.py`, `src/models/service_type.py`, `src/models/service_bay.py`, `src/models/technician.py`, `src/models/vehicle.py`, `src/models/dealership.py`
- [X] T021 [US1] Create initial Alembic migration creating all seven tables (`appointments`, `service_types`, `service_bays`, `technicians`, `technician_qualifications`, `vehicles`, `dealerships`) with all seven partial/composite indexes from `data-model.md` in `alembic/versions/0001_initial_schema.py`
- [X] T022 [US1] Implement `BookAppointment` use case in `src/application/use_cases/BookAppointment.py`: validate `start_time` is future, resolve `vehicle_id` ownership (FR-009), resolve `dealership_id` and `service_type_id`, calculate `end_time`, call repository atomic reservation, return `Appointment` domain entity or raise `BookingError(BookingErrorCode)`; use `AbstractAppointmentRepository` only — makes T015 pass
- [X] T023 [US1] Implement `PostgresAppointmentRepository.book_appointment()` with explicit `AsyncSession` transaction: `SELECT service_bays FOR UPDATE SKIP LOCKED` (no overlap with CONFIRMED appointments), `SELECT technicians FOR UPDATE SKIP LOCKED` (qualified + no overlap), `INSERT INTO appointments`, `COMMIT` in `src/repository/postgres.py`
- [X] T024 [US1] Add Redis cache-aside to `PostgresAppointmentRepository.get_service_type()` and `get_dealership()`: try `GET "service_type:{id}"` → miss → SELECT + `SETEX` TTL from `Settings.cache_ttl_seconds` in `src/repository/postgres.py`
- [X] T025 [P] [US1] Create `BookAppointmentInput` Pydantic v2 model (`vehicle_id: int`, `service_type_id: int`, `dealership_id: int`, `requested_start_time: AwareDatetime`) with field validators in `src/presentation/inputs.py`
- [X] T026 [P] [US1] Create `AppointmentView` Pydantic v2 response model (all `Appointment` domain fields serialized to camelCase-compatible JSON) in `src/presentation/views/appointment.py`
- [X] T027 [US1] Implement `POST /api/v1/appointments` route: extract `customer_id` from request state (injected by auth middleware), call `BookAppointment`, return `AppointmentView` with `status_code=201` and `Location` header in `src/presentation/routes/appointments.py`
- [X] T028 [US1] Wire `BookAppointment` use case, `PostgresAppointmentRepository`, and `SubscriptionService` into `bootstrap()` factory; expose `get_use_cases()` FastAPI dependency in `src/bootstrap.py`
- [X] T029 [US1] Write PostgreSQL integration test for `book_appointment()`: successful reservation, ServiceBay unavailable, Technician unavailable, unknown IDs — using testcontainers in `src/tests/integration/test_repository.py`
- [X] T030 [US1] Write concurrency integration test: launch 50 simultaneous async requests for the same single available slot; assert exactly 1 `CONFIRMED` response and exactly 49 rejection responses; assert database has exactly 1 `Appointment` row — in `src/tests/integration/test_booking_concurrency.py`

**Checkpoint**: User Story 1 fully functional and independently testable. `POST /api/v1/appointments` returns confirmed bookings with zero double-bookings.

---

## Phase 4: User Story 2 — Structured Rejection with Reason (Priority: P2)

**Goal**: Every failed booking request returns a structured `ErrorResponse` with a machine-readable `error_code` and human-readable `message`. All nine `BookingErrorCode` values map to correct HTTP status codes. `NO_QUALIFIED_TECHNICIAN` is distinct from `NO_AVAILABLE_TECHNICIAN`.

**Independent Test**: Submit one request per rejection scenario; assert each returns the correct `error_code`, `message`, and HTTP status code. No infrastructure beyond the running API required.

### Tests — User Story 2 (write first, confirm failure before T032)

- [X] T031 [P] [US2] Extend `src/tests/unit/use_cases/test_book_appointment.py` with explicit assertions on `error.error_code` value for each rejection path: `NO_AVAILABLE_SERVICE_BAY`, `NO_QUALIFIED_TECHNICIAN`, `NO_AVAILABLE_TECHNICIAN`, `INVALID_REQUESTED_TIME`, `RESOURCE_NOT_FOUND` (unknown dealership), `RESOURCE_NOT_FOUND` (vehicle owned by other customer)

### Implementation — User Story 2

- [X] T032 [US2] Implement FastAPI exception handlers in `src/presentation/routes/appointments.py`: map `BookingError(BookingErrorCode)` → `ErrorResponse(error_code, message, details)` JSON body with correct HTTP status codes (`400` validation, `404` not-found, `409` conflict, `422` schema, `500` internal)
- [X] T033 [P] [US2] Implement `NotifyBookingConfirmedEffect` (logs confirmed appointment ID + customer ID at INFO level; stub `details` dict for future SMS/email/webhook) in `src/subscriptions/effects/notify_booking_confirmed.py`
- [X] T034 [US2] Implement `SubscriptionService[Appointment]` generic dispatcher in `src/subscriptions/service.py`; register `NotifyBookingConfirmedEffect` in `src/subscriptions/bootstrap.py`; update `bootstrap()` factory to inject into `BookAppointment` use case in `src/bootstrap.py`
- [X] T035 [US2] Write E2E tests for all rejection scenarios via httpx `ASGITransport` (no real server): past time → `INVALID_REQUESTED_TIME` 400, unknown dealership → `RESOURCE_NOT_FOUND` 404, no ServiceBay → `NO_AVAILABLE_SERVICE_BAY` 409, no qualified Technician → `NO_QUALIFIED_TECHNICIAN` 409, Pydantic schema error → `VALIDATION_ERROR` 422 in `src/tests/e2e/test_appointments_api.py`

**Checkpoint**: All rejection paths return machine-readable `error_code` + human-readable `message` with correct HTTP status codes. 100% of FR-007 acceptance scenarios pass.

---

## Phase 5: User Story 3 — Retrieve a Confirmed Appointment (Priority: P3)

**Goal**: Any confirmed `Appointment` can be retrieved by its ID by the owning customer. Requests from a different customer return `404 RESOURCE_NOT_FOUND` — the record's existence is not disclosed (FR-012).

**Independent Test**: Create a confirmed appointment via `POST`, then `GET` it → `200` with all fields. `GET` the same ID authenticated as a different customer → `404`. `GET` a non-existent integer ID → `404`.

### Tests — User Story 3 (write first, confirm failure before T037)

- [X] T036 [P] [US3] Write failing unit tests for `GetAppointment` use case in `src/tests/unit/use_cases/test_get_appointment.py`: found + owned → returns `Appointment`, not found → raises `BookingError(RESOURCE_NOT_FOUND)`, found but owned by different `customer_id` → raises `BookingError(RESOURCE_NOT_FOUND)` (same error, no disclosure)

### Implementation — User Story 3

- [X] T037 [US3] Implement `GetAppointment` use case in `src/application/use_cases/GetAppointment.py`: call `repository.get_by_id(appointment_id)`, if `None` raise `BookingError(RESOURCE_NOT_FOUND)`, if `appointment.customer_id != requesting_customer_id` raise `BookingError(RESOURCE_NOT_FOUND)`, else return `Appointment` domain entity
- [X] T038 [US3] Add `get_by_id(appointment_id: int) -> Appointment | None` to `FakeAppointmentRepository` in `src/repository/fake.py` and `PostgresAppointmentRepository` (`SELECT * FROM appointments WHERE id = :id`) in `src/repository/postgres.py`; update `AbstractAppointmentRepository` Protocol in `src/repository/abstract.py`
- [X] T039 [US3] Implement `GET /api/v1/appointments/{appointment_id}` route: extract `customer_id` from request state, call `GetAppointment`, return `AppointmentView` 200 or propagate `BookingError` to handler in `src/presentation/routes/appointments.py`
- [X] T040 [US3] Extend E2E test suite: `GET` owned appointment → `200` with all fields match, `GET` foreign appointment (different `customer_id`) → `404 RESOURCE_NOT_FOUND`, `GET` non-existent integer ID → `404 RESOURCE_NOT_FOUND` in `src/tests/e2e/test_appointments_api.py`

**Checkpoint**: User Story 3 fully functional and independently testable. `GET /api/v1/appointments/{id}` returns confirmed records to owning customers only.

---

## Final Phase: Polish & Cross-Cutting Concerns

- [X] T041 [P] Run `pytest --cov=src --cov-report=term-missing` and confirm ≥90% line coverage on `src/application/` and `src/domains/` layers and ≥70% overall; add coverage thresholds to `pyproject.toml` `[tool.pytest.ini_options]` so the CI gate fails automatically
- [X] T042 [P] Run `ruff check src/ --fix` and `mypy src/`; resolve all remaining lint errors and type annotation gaps across all layers
- [X] T043 [P] Audit `alembic/versions/0001_initial_schema.py` against `data-model.md` index table; confirm all seven partial/composite indexes are present and correctly scoped (`WHERE status='CONFIRMED'` on partial indexes)
- [X] T044 [P] Smoke-test `docker compose up --build` end-to-end: verify `migrate` service exits 0, `app` service reaches healthy state, and `curl localhost:8000/health` returns `{"status": "ok"}`
- [X] T045 Scale concurrency test to 500 simultaneous requests in `src/tests/integration/test_booking_concurrency.py`; assert exactly 1 `CONFIRMED` and exactly 499 rejections (SC-002 + SC-003 full verification)

---

## Dependencies (Story Completion Order)

```
Phase 1 (Setup)
    │
    ▼
Phase 2 (Foundational)
    │
    ▼
Phase 3 (US1 — P1) ◄── Must complete before US2 and US3 start
    │               │
    ▼               ▼
Phase 4 (US2)   Phase 5 (US3)   ◄── US2 and US3 can run in parallel
    │               │
    └───────┬───────┘
            ▼
    Final Phase (Polish)
```

**Within Phase 3** (sequential dependencies):
- T015, T016 (tests) → can start immediately after Phase 2; run in parallel with each other
- T017, T018, T019 (domain entities) → no dependencies on each other; run in parallel
- T020 (ORM models) → requires T017–T019
- T021 (migration) → requires T020
- T022 (BookAppointment use case) → requires T017–T019 + T010 + T011; makes T015 pass
- T023 (PostgresRepository) → requires T020 + T022
- T024 (Redis cache) → extends T023
- T025, T026 (input/view models) → independent; run in parallel
- T027 (POST route) → requires T022 + T025 + T026
- T028 (bootstrap wiring) → requires T022 + T023
- T029, T030 (integration + concurrency tests) → require T021 + T023

---

## Parallel Execution Examples

### Phase 3 — US1 parallel work across two developers

| Developer A | Developer B |
|-------------|-------------|
| T015 — Write failing unit tests for BookAppointment | T016 — Write failing unit tests for domain entities |
| T017 — Appointment domain entity | T018 — ServiceType + ServiceBay domain entities |
| T019 — Technician + Vehicle + Dealership domain entities | T020 — ORM models (after T017–T019) |
| T022 — BookAppointment use case | T025 — BookAppointmentInput Pydantic model |
| T023 — PostgresRepository | T026 — AppointmentView response model |
| T024 — Redis cache | T028 — Bootstrap wiring |
| T029 — Repository integration test | T030 — Concurrency integration test |

### Phase 4 + Phase 5 — parallel after US1 checkpoint

| Developer A (US2) | Developer B (US3) |
|-------------------|-------------------|
| T031 — Extend rejection unit tests | T036 — GetAppointment unit tests |
| T032 — Exception handler middleware | T037 — GetAppointment use case |
| T033 — NotifyBookingConfirmedEffect | T038 — get_by_id repository method |
| T034 — SubscriptionService wiring | T039 — GET route |
| T035 — E2E rejection tests | T040 — E2E retrieval + isolation tests |

---

## Implementation Strategy

**MVP Scope** (Phase 1 + Phase 2 + Phase 3 = T001–T030):
Delivers User Story 1 in full: atomic booking, zero double-bookings, confirmed Appointment record, all validation rejections. Deployable and independently demonstrable.

**Full v1** (MVP + Phase 4 + Phase 5 = T001–T040):
Adds structured rejection error codes (US2) and appointment retrieval with customer isolation (US3). All functional requirements FR-001–FR-012 satisfied.

**Production-ready** (Full v1 + Polish = T001–T045):
Adds coverage gates, linting, Docker smoke test, and 500-request scale concurrency verification. Satisfies all success criteria SC-001–SC-006.
