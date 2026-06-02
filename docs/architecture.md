# Architecture

## Assumptions

- Service duration is predefined per ServiceType and stored in the system; the service does not calculate or estimate durations dynamically.
- Each Dealership's set of ServiceBays and Technicians, along with Technician qualification data, is already maintained in the system as reference data; this service reads but does not manage that data.
- Authentication and customer identity verification are handled by an upstream gateway; this service receives a pre-verified customer ID and does not perform authentication itself.
- A Technician can only be assigned to one Appointment at a time (no parallel assignments).
- A ServiceBay can only host one Appointment at a time.
- Business hours and dealership operating schedules are out of scope for v1; the service does not enforce time-of-day or day-of-week restrictions.
- Appointment cancellation, rescheduling, and waitlisting are out of scope for v1.
- Multi-vehicle appointments (a single appointment for more than one vehicle) are out of scope for v1.

## Overview

The Unified Service Scheduler is a FastAPI backend for booking and retrieving automotive service appointments. The service is organized around a small set of layers:

- `src/app.py`: FastAPI application factory, middleware, exception handlers, and route mounting.
- `src/presentation/`: HTTP route handlers and request/response schemas.
- `src/application/use_cases/`: business workflows for booking and retrieval.
- `src/domains/`: pure domain objects and value types.
- `src/repository/`: persistence abstractions and implementations.
- `src/models/`: SQLAlchemy ORM models.
- `alembic/`: schema and seed migrations.

The current implementation follows a pragmatic clean-architecture shape: HTTP concerns stay in the presentation layer, business rules live in use cases, and database access stays behind the repository interface.

## Entity Relationship Overview

```
Customer ──< Vehicle
                │
                │ books for
                ▼
Dealership ──< ServiceBay ─────────────────────────────┐
     │                                                  │ assigned to
     └──< Technician >── TechnicianQualification        │
               │               │                        │
               │ qualified for │                        │
               │               ▼                        │
               │          ServiceType ──────────────────┤
               │          (duration_minutes)             │
               │                                         │
               └─────────────── Appointment ─────────────┘
                                (confirmed booking)
```
![alt text](er_diagram.png)
## State Transitions

### Appointment Status
```
              book_appointment()
                     │
                     ▼
               ┌───────────┐
               │ CONFIRMED  │  ← only state in v1
               └───────────┘
                     │
           cancel_appointment()  [OUT OF SCOPE v1]
                     │
                     ▼
               ┌───────────┐
               │ CANCELLED  │
               └───────────┘
```

---

## Validation Rules

| Rule | Where enforced | Error code |
|------|---------------|-----------|
| `start_time` must be in the future | Use case (BookAppointment) | `INVALID_REQUESTED_TIME` |
| `vehicle_id` must belong to `customer_id` | Use case (BookAppointment) | `RESOURCE_NOT_FOUND` |
| `dealership_id` must exist | Repository lookup | `RESOURCE_NOT_FOUND` |
| `service_type_id` must exist | Repository lookup | `RESOURCE_NOT_FOUND` |
| ServiceBay available for time window | Repository (SELECT FOR UPDATE SKIP LOCKED) | `NO_AVAILABLE_SERVICE_BAY` |
| Technician qualified for ServiceType | Repository (SELECT FOR UPDATE SKIP LOCKED) | `NO_QUALIFIED_TECHNICIAN` |
| Technician available for time window | Repository (SELECT FOR UPDATE SKIP LOCKED) | `NO_AVAILABLE_TECHNICIAN` |
| `duration_minutes` extends feasibly | Derived from ServiceType record | `INSUFFICIENT_AVAILABILITY_WINDOW` |

## Request Flow

### Booking

`POST /api/v1/appointments` flows through these steps:

1. FastAPI receives the request in `src/app.py`.
2. In development mode, middleware reads `X-Customer-Id` and stores it in `request.state.customer_id`.
3. `src/presentation/appointments.py` validates the request body and resolves `customer_id` through `_get_customer_id()`.
4. `BookAppointmentUseCase` validates the request:
   - requested time must be in the future
   - service type must exist
   - dealership must exist
   - vehicle must belong to the requesting customer
5. The repository derives availability by finding an open service bay and a qualified technician.
6. The repository persists the appointment and returns the confirmed domain entity.
7. The presentation layer serializes that domain entity into the API response.

### Retrieval

`GET /api/v1/appointments/{appointment_id}` is simpler:

1. Resolve `customer_id` from request state or debug header.
2. Call `GetAppointmentUseCase`.
3. Query by `appointment_id` and `customer_id` together.
4. Return the appointment if it exists; otherwise raise `RESOURCE_NOT_FOUND`.

## Layer Responsibilities

## Presentation

- Files: `src/presentation/router.py`, `src/presentation/appointments.py`, `src/presentation/schemas.py`
- Owns HTTP-specific concerns:
  - route definitions
  - request parsing
  - OpenAPI metadata
  - dependency injection wiring
  - translation of domain objects into API response models

## Application

- Files: `src/application/use_cases/BookAppointment.py`, `src/application/use_cases/GetAppointment.py`
- Owns workflow logic:
  - validation ordering
  - booking orchestration
  - retrieval rules
  - raising business errors through `BookingError`

## Domain

- Files under `src/domains/`
- Contains pure Python types only.
- No FastAPI or SQLAlchemy dependencies.
- Key entities include:
  - `Appointment`
  - `ServiceType`
  - `Dealership`
  - `Vehicle`
  - `ServiceBay`
  - `Technician`
  - `AvailabilityQuery`
  - `AvailabilityResult`

## Repository

- Interface: `src/repository/abstract.py`
- Implementations:
  - `src/repository/postgres.py`
  - `src/repository/fake.py`

The use cases depend on `AbstractAppointmentRepository`, not on SQLAlchemy directly. That keeps unit tests fast and lets the fake repository stand in for the real database in most test cases.

## Persistence

- SQLAlchemy models live in `src/models/` with one model per file.
- `Base` is defined in `src/models/__init__.py` and re-exports the model classes.
- Alembic reads model metadata from the shared declarative base.

The current database uses integer primary keys for all entities.

## Infrastructure

`src/bootstrap.py` lazily initializes:

- the async SQLAlchemy engine
- the async session factory
- the Redis client

These objects are exposed through FastAPI dependencies such as `get_db()` and `get_redis()`.

## Redis Caching Strategy

Redis is used as an optional cache for low-churn reference data in the PostgreSQL repository.

### What is cached

- `ServiceType`
- `Dealership`

These reads happen during booking validation and are good cache candidates because they change infrequently compared with appointment traffic.

### Where caching lives

Caching is implemented inside `src/repository/postgres.py`, not in the use cases or route layer.

That keeps the application layer unaware of cache mechanics and preserves the repository contract:

- use cases ask for `get_service_type()` and `get_dealership()`
- the repository decides whether to serve those reads from Redis or PostgreSQL

### Cache pattern

The implementation uses a cache-aside pattern:

1. Build a cache key from the entity ID.
2. Try Redis first.
3. If there is a hit, deserialize the cached JSON into the matching domain object.
4. If there is a miss, query PostgreSQL.
5. Serialize the domain object and write it back to Redis with a TTL.

Current key formats:

- `service_type:{id}`
- `dealership:{id}`

### TTL and invalidation

The TTL comes from `Settings.cache_ttl_seconds` in `src/config.py` and is passed into the repository from `src/presentation/appointments.py`.

Current invalidation is time-based only:

- cached entries expire automatically after the configured TTL
- there is no active write-through or pub/sub invalidation path yet

This is acceptable for the current service because the cached entities are treated as reference data rather than rapidly changing transactional state.

### Failure behavior

- If Redis is available, the repository uses it for cache lookups and writes.
- If Redis is not bootstrapped, the request still works and falls back to PostgreSQL reads.
- The fake repository used in unit tests does not implement caching.

### Why appointments are not cached

Appointments are transactional and concurrency-sensitive. The service relies on PostgreSQL as the source of truth for:

- availability checks
- row locking
- final persisted appointment state

Caching appointments or availability decisions in Redis would risk stale reads and would complicate correctness under contention.

## Concurrency Strategy

The repository uses PostgreSQL row locking to avoid double booking. Availability selection is performed with `SELECT ... FOR UPDATE SKIP LOCKED`, which is the core concurrency control mechanism for slot contention.

That means when multiple requests compete for the same slot:

- one request locks the winning candidate rows
- competing requests skip already-locked rows
- only one appointment can be persisted for the final available slot

## Development-Only Debug Identity

When `APP_ENV=development`, `src/app.py` enables a temporary debug path:

- `X-Customer-Id` is accepted as a request header
- the middleware writes it to `request.state.customer_id`
- Swagger UI can send it because the header is declared in the dependency signature

This is intended for local development only and should not replace real JWT-based identity propagation in production.