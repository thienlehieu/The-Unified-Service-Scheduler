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

![alt text](architecture_diagram.png)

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

![alt text](dataflow_diagram.png)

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

### Failure behavior

- If Redis is available, the repository uses it for cache lookups and writes.
- If Redis is not bootstrapped, the request still works and falls back to PostgreSQL reads.
- The fake repository used in unit tests does not implement caching.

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