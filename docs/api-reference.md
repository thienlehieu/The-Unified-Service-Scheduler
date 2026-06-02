# API Reference

## Base URL

- Local app: `http://localhost:8000`
- Versioned API base: `/api/v1`

## Authentication

The application expects `customer_id` to come from upstream authentication.

For local development, you can use the temporary debug header:

```http
X-Customer-Id: 42
```

In development mode this header is accepted by the request dependency and is also visible in Swagger UI.

## Endpoints

### `GET /health`

Returns service status.

Response:

```json
{
  "status": "ok",
  "version": "0.1.0"
}
```

### `POST /api/v1/appointments`

Creates a confirmed appointment if a service bay and qualified technician are available.

Request body:

```json
{
  "vehicle_id": 1,
  "dealership_id": 1,
  "service_type_id": 1,
  "requested_start": "2026-06-15T09:00:00Z"
}
```

Notes:

- `customer_id` is not part of the JSON body.
- `requested_start` must be in the future.
- IDs are integers.

Example request:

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

Success response:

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
  "end_time": "2026-06-15T10:00:00Z",
  "status": "CONFIRMED",
  "version": 1,
  "created_at": "2026-06-02T10:00:00Z",
  "updated_at": "2026-06-02T10:00:00Z"
}
```

Common failure modes:

- `422 VALIDATION_ERROR`: invalid body or invalid `X-Customer-Id`
- `422 INVALID_REQUESTED_TIME`: start time is in the past
- `422 RESOURCE_NOT_FOUND`: dealership, service type, or owned vehicle not found
- `422 NO_AVAILABLE_SERVICE_BAY`: no open bay for the requested slot
- `422 NO_QUALIFIED_TECHNICIAN`: no technician is qualified for that service type
- `422 NO_AVAILABLE_TECHNICIAN`: technicians exist but none are free

The current exception handler returns business errors as `422` responses with this shape:

```json
{
  "error": "RESOURCE_NOT_FOUND",
  "detail": "..."
}
```

### `GET /api/v1/appointments/{appointment_id}`

Returns an appointment owned by the requesting customer.

Example request:

```bash
curl http://localhost:8000/api/v1/appointments/1 \
  -H "X-Customer-Id: 42"
```

Success response:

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
  "end_time": "2026-06-15T10:00:00Z",
  "status": "CONFIRMED",
  "version": 1,
  "created_at": "2026-06-02T10:00:00Z",
  "updated_at": "2026-06-02T10:00:00Z"
}
```

If the appointment is missing or belongs to a different customer, the API returns a business error response.

## Swagger UI

Swagger UI is available at `/docs` when `APP_ENV=development`.

To test booking or retrieval in Swagger UI:

1. Open `http://localhost:8000/docs`.
2. Expand an appointments endpoint.
3. Click `Try it out`.
4. Fill in the `X-Customer-Id` header.
5. Submit the request.

## Data Types

- IDs: integer
- Timestamps: ISO 8601 UTC strings
- Appointment status: `CONFIRMED`

## Source Files

- HTTP routes: `src/presentation/appointments.py`
- API router: `src/presentation/router.py`
- Request/response schemas: `src/presentation/schemas.py`
- App wiring: `src/app.py`