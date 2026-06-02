# Data Model: Appointment Scheduler Backend Service

**Date**: 2026-06-01
**Branch**: `001-appointment-scheduler`
**Phase**: 1 — Design artifacts

---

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

---

## Domain Entities

### Customer
**Purpose**: Represents the person requesting the appointment. Identity is managed externally; this service receives a pre-verified customer ID.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| `id` | integer | PK, immutable | Internal primary key |
| `created_at` | datetime (UTC) | Non-null | When first seen by this service |

> Customer records are read-only reference data. This service does not create or manage customers.

---

### Vehicle
**Purpose**: The vehicle to be serviced. Associated with one Customer.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| `id` | integer | PK, immutable | Internal primary key |
| `customer_id` | integer | FK → Customer, Non-null | Owner of the vehicle |
| `created_at` | datetime (UTC) | Non-null | — |

**Relationships**:
- Belongs to one `Customer`
- Can appear in many `Appointment`s (across different times)

---

### Dealership
**Purpose**: Physical service location. Contains ServiceBays and employs Technicians.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| `id` | integer | PK, immutable | — |
| `name` | string (255) | Non-null | — |
| `created_at` | datetime (UTC) | Non-null | — |

**Relationships**:
- Has many `ServiceBay`s
- Employs many `Technician`s

---

### ServiceType
**Purpose**: A category of automotive service. Defines the duration used to calculate the appointment time window.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| `id` | integer | PK, immutable | — |
| `name` | string (255) | Non-null, unique | e.g. "Oil Change" |
| `duration_minutes` | integer | Non-null, > 0 | Drives end_time calculation |
| `created_at` | datetime (UTC) | Non-null | — |

**Business rules**:
- `duration_minutes` must be positive (> 0)
- A ServiceType is immutable after creation (changing duration would invalidate existing time windows)

---

### ServiceBay
**Purpose**: A physical workspace within a Dealership where a single vehicle is serviced at a time.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| `id` | integer | PK, immutable | — |
| `dealership_id` | integer | FK → Dealership, Non-null | — |
| `name` | string (100) | Non-null | e.g. "Bay 1", "Bay A" |
| `is_active` | boolean | Non-null, default true | Inactive bays are excluded from availability |
| `created_at` | datetime (UTC) | Non-null | — |

**Constraints**:
- Cannot host more than one confirmed `Appointment` with overlapping time windows
- Only `is_active = true` bays are candidates for booking

---

### Technician
**Purpose**: A staff member at a Dealership, qualified to perform one or more ServiceTypes. Can be assigned to at most one Appointment at a time.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| `id` | integer | PK, immutable | — |
| `dealership_id` | integer | FK → Dealership, Non-null | Technicians are dealership-scoped |
| `name` | string (255) | Non-null | — |
| `is_active` | boolean | Non-null, default true | Inactive technicians excluded from availability |
| `created_at` | datetime (UTC) | Non-null | — |

**Constraints**:
- Cannot be assigned to more than one confirmed `Appointment` with overlapping time windows
- Must have a `TechnicianQualification` record for the requested `ServiceType`

---

### TechnicianQualification
**Purpose**: Join table recording which ServiceTypes a Technician is qualified to perform.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| `technician_id` | integer | FK → Technician, PK (composite) | — |
| `service_type_id` | integer | FK → ServiceType, PK (composite) | — |
| `granted_at` | datetime (UTC) | Non-null | When qualification was added |

**Constraints**:
- `(technician_id, service_type_id)` is unique (composite PK)

---

### Appointment
**Purpose**: A confirmed booking record. The central entity of the service. Links a Customer, Vehicle, ServiceType, ServiceBay, and Technician to a confirmed time window.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| `id` | integer | PK, immutable | Database-generated primary key; returned on creation |
| `customer_id` | integer | FK → Customer, Non-null | Pre-verified by upstream gateway |
| `vehicle_id` | integer | FK → Vehicle, Non-null | Must belong to `customer_id` |
| `dealership_id` | integer | FK → Dealership, Non-null | Derived from ServiceBay's dealership |
| `service_type_id` | integer | FK → ServiceType, Non-null | — |
| `service_bay_id` | integer | FK → ServiceBay, Non-null | Assigned by the booking use case |
| `technician_id` | integer | FK → Technician, Non-null | Assigned by the booking use case |
| `start_time` | datetime (UTC, timezone-aware) | Non-null | Desired start time from request |
| `end_time` | datetime (UTC, timezone-aware) | Non-null | `start_time + service_type.duration_minutes` |
| `status` | enum | Non-null, default `CONFIRMED` | `CONFIRMED` only in v1; `CANCELLED` reserved |
| `version` | integer | Non-null, default 1 | Optimistic lock field (constitution IV) |
| `created_at` | datetime (UTC) | Non-null | — |
| `updated_at` | datetime (UTC) | Non-null | Updated on every write |

**Constraints**:
- `start_time` must be in the future at time of booking (validated by use case)
- `end_time = start_time + duration_minutes` (always computed, never accepted from caller)
- `vehicle_id` must belong to `customer_id` (validated by use case against Vehicle table)
- No two CONFIRMED appointments may share the same `service_bay_id` with overlapping `(start_time, end_time)`
- No two CONFIRMED appointments may share the same `technician_id` with overlapping `(start_time, end_time)`

**State machine** (v1):
```
[created] → CONFIRMED
            CONFIRMED → CANCELLED (out of scope v1, reserved)
```

---

## Database Indexes

| Table | Index | Type | Rationale |
|-------|-------|------|-----------|
| `appointments` | `(service_bay_id, start_time, end_time)` WHERE `status='CONFIRMED'` | B-tree partial | Availability check — ServiceBay overlap query |
| `appointments` | `(technician_id, start_time, end_time)` WHERE `status='CONFIRMED'` | B-tree partial | Availability check — Technician overlap query |
| `appointments` | `(customer_id)` | B-tree | Customer appointment lookup |
| `appointments` | `(dealership_id, start_time)` | B-tree | Dealership schedule lookup |
| `technician_qualifications` | `(technician_id, service_type_id)` | B-tree (composite PK) | Qualification check |
| `service_bays` | `(dealership_id)` WHERE `is_active=true` | B-tree partial | Candidate bay lookup |
| `technicians` | `(dealership_id)` WHERE `is_active=true` | B-tree partial | Candidate technician lookup |

---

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

---

## ORM Model Conventions (`src/models/`)

Each ORM model provides three class methods to bridge domain ↔ persistence:

```python
class AppointmentModel(Base):
    # ...

    @classmethod
    def from_domain(cls, appointment: Appointment) -> "AppointmentModel": ...

    def to_domain(self) -> Appointment: ...

    @classmethod
    def from_stream_dict(cls, data: dict) -> "AppointmentModel": ...  # for event sourcing / CDC
```

- ORM models live exclusively in `src/models/`; domain entities live in `src/domains/`
- Use cases operate only on domain entities; they never import ORM models
- ORM models never contain business logic

---

## Domain Entity Conventions (`src/domains/`)

- Domain entities are pure Python `dataclass`es with no SQLAlchemy or FastAPI imports
- All fields are typed with `typing` annotations
- Domain entities expose only domain operations (e.g., `calculate_end_time()`)
- No validation framework decorators on domain entities; validation is the use case's responsibility
