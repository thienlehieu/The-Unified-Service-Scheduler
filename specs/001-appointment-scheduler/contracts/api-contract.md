# API Contract: Appointment Scheduler Backend Service

**Version**: v1
**Date**: 2026-06-01
**Base Path**: `/api/v1`
**Format**: JSON over HTTP (REST)
**Auth**: Bearer token (JWT) supplied by upstream gateway — validated by middleware; `customer_id` extracted from token claims, not from request body.

---

## Common Types

### Integer ID
All entity IDs are integer primary keys.
```
1
```

### Datetime
All datetime values are ISO 8601, UTC, with `Z` suffix.
```
"2026-06-15T09:00:00Z"
```

### ErrorResponse
Returned for all 4xx and 5xx responses.
```json
{
  "error_code": "NO_AVAILABLE_SERVICE_BAY",
  "message": "No service bay is available at the requested dealership for the specified time window.",
  "details": {}
}
```

| Field | Type | Description |
|-------|------|-------------|
| `error_code` | string (enum) | Machine-readable reason code |
| `message` | string | Human-readable explanation |
| `details` | object | Optional — additional context (e.g. conflicting appointment ID) |

---

## Endpoints

---

### POST /api/v1/appointments

**Purpose**: Request a new service appointment. Atomically checks ServiceBay and Technician availability for the entire service duration. Creates a confirmed Appointment record if resources are available.

**Authentication**: Required (Bearer JWT)

#### Request Body

```json
{
  "vehicle_id": 1,
  "service_type_id": 1,
  "dealership_id": 1,
  "requested_start_time": "2026-06-15T09:00:00Z"
}
```

| Field | Type | Required | Constraints |
|-------|------|----------|-------------|
| `vehicle_id` | integer | Yes | Must belong to the authenticated customer |
| `service_type_id` | integer | Yes | Must reference a known ServiceType |
| `dealership_id` | integer | Yes | Must reference a known Dealership |
| `requested_start_time` | datetime (UTC) | Yes | Must be in the future |

> `customer_id` is NOT in the request body. It is extracted from the JWT claims by the gateway and injected as a trusted request attribute.

#### Success Response — `201 Created`

```json
{
  "id": 1,
  "customer_id": 42,
  "vehicle_id": 1,
  "dealership_id": 1,
  "service_type_id": 1,
  "service_bay_id": 1,
  "technician_id": 1,
  "start_time": "2026-06-15T09:00:00Z",
  "end_time": "2026-06-15T09:30:00Z",
  "status": "CONFIRMED",
  "created_at": "2026-06-01T12:34:56Z"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `id` | integer | Unique appointment identifier |
| `customer_id` | integer | Authenticated customer |
| `vehicle_id` | integer | Vehicle being serviced |
| `dealership_id` | integer | Location of service |
| `service_type_id` | integer | Type of service |
| `service_bay_id` | integer | Assigned service bay |
| `technician_id` | integer | Assigned technician |
| `start_time` | datetime | Confirmed start (matches `requested_start_time`) |
| `end_time` | datetime | `start_time + service_type.duration_minutes` |
| `status` | string | Always `CONFIRMED` in v1 |
| `created_at` | datetime | When the record was persisted |

#### Error Responses

| HTTP Status | `error_code` | Trigger |
|------------|-------------|---------|
| `400` | `INVALID_REQUESTED_TIME` | `requested_start_time` is in the past |
| `400` | `INSUFFICIENT_AVAILABILITY_WINDOW` | Service duration would extend unreasonably far |
| `404` | `RESOURCE_NOT_FOUND` | `vehicle_id`, `service_type_id`, or `dealership_id` does not exist, or vehicle does not belong to customer |
| `409` | `NO_AVAILABLE_SERVICE_BAY` | No ServiceBay at the dealership is free for the full time window |
| `409` | `NO_QUALIFIED_TECHNICIAN` | No Technician at the dealership is qualified for this ServiceType |
| `409` | `NO_AVAILABLE_TECHNICIAN` | Qualified Technicians exist but none are free for the full time window |
| `409` | `NO_RESOURCES_AVAILABLE` | Both ServiceBay and Technician unavailable simultaneously |
| `422` | `VALIDATION_ERROR` | Request body fails schema validation (Pydantic) |
| `500` | `INTERNAL_ERROR` | Unexpected server error |

---

### GET /api/v1/appointments/{appointment_id}

**Purpose**: Retrieve a confirmed Appointment record by its unique ID.

**Authentication**: Required (Bearer JWT). Callers may only retrieve appointments belonging to their `customer_id`.

#### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `appointment_id` | integer | The appointment's unique identifier |

#### Success Response — `200 OK`

Same schema as the `201 Created` response for `POST /api/v1/appointments`.

```json
{
  "id": 1,
  "customer_id": 42,
  "vehicle_id": 1,
  "dealership_id": 1,
  "service_type_id": 1,
  "service_bay_id": 1,
  "technician_id": 1,
  "start_time": "2026-06-15T09:00:00Z",
  "end_time": "2026-06-15T09:30:00Z",
  "status": "CONFIRMED",
  "created_at": "2026-06-01T12:34:56Z"
}
```

#### Error Responses

| HTTP Status | `error_code` | Trigger |
|------------|-------------|---------|
| `404` | `RESOURCE_NOT_FOUND` | No Appointment exists with the given ID, or it belongs to a different customer |
| `422` | `VALIDATION_ERROR` | `appointment_id` is not a valid integer |
| `500` | `INTERNAL_ERROR` | Unexpected server error |

---

## Error Code Registry

| Code | Category | Description |
|------|----------|-------------|
| `INVALID_REQUESTED_TIME` | Validation | `requested_start_time` is in the past |
| `INSUFFICIENT_AVAILABILITY_WINDOW` | Validation | Duration extends beyond system limits |
| `RESOURCE_NOT_FOUND` | Not Found | Referenced entity does not exist or caller has no access |
| `NO_AVAILABLE_SERVICE_BAY` | Conflict | All service bays occupied for the time window |
| `NO_QUALIFIED_TECHNICIAN` | Conflict | No technician at this dealership is qualified for the service type |
| `NO_AVAILABLE_TECHNICIAN` | Conflict | Qualified technicians exist but none are free for the time window |
| `NO_RESOURCES_AVAILABLE` | Conflict | Both service bay and technician unavailable |
| `VALIDATION_ERROR` | Validation | Request body or path parameter schema failure |
| `INTERNAL_ERROR` | Server | Unexpected internal error |

---

## Headers

### Request Headers

| Header | Required | Description |
|--------|----------|-------------|
| `Authorization` | Yes | `Bearer <JWT>` — issued by upstream auth gateway |
| `Content-Type` | Yes (POST) | `application/json` |
| `Accept` | No | `application/json` (default) |

### Response Headers

| Header | Value | Description |
|--------|-------|-------------|
| `Content-Type` | `application/json` | Always |
| `Location` | `/api/v1/appointments/{id}` | POST success only |

---

## Versioning Policy

- The API version is embedded in the URL path (`/api/v1/`).
- Breaking changes (removed fields, changed semantics) require a new version (`/api/v2/`).
- Additive changes (new optional fields, new error codes) are non-breaking and do not require a version bump.
- Old versions are maintained for a minimum of 6 months after a new version is released.
