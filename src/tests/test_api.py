"""API-level tests using httpx AsyncClient (T041–T045, Polish phase)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.app import create_app
from src.domains.appointment import Appointment, AppointmentStatus
from src.errors import BookingError, BookingErrorCode


# ---------------------------------------------------------------------------
# App fixture — no real DB needed; we mock the use case
# ---------------------------------------------------------------------------

@pytest.fixture()
def app():
    return create_app()


@pytest.fixture()
async def client(app) -> AsyncClient:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# T041 — Health endpoint
# ---------------------------------------------------------------------------

async def test_health_endpoint(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


# ---------------------------------------------------------------------------
# T042 — BookingError is serialised to 422 with error/detail body
# ---------------------------------------------------------------------------

async def test_booking_error_response_shape(client: AsyncClient, app) -> None:
    from src.presentation.appointments import _get_use_case, _get_customer_id

    async def mock_use_case():
        uc = AsyncMock()
        uc.execute.side_effect = BookingError(BookingErrorCode.NO_AVAILABLE_SERVICE_BAY)
        return uc

    app.dependency_overrides[_get_use_case] = mock_use_case
    app.dependency_overrides[_get_customer_id] = lambda: 42

    future_start = (datetime.now(tz=timezone.utc) + timedelta(days=1)).isoformat()
    response = await client.post(
        "/api/v1/appointments",
        json={
            "vehicle_id": 1,
            "dealership_id": 1,
            "service_type_id": 1,
            "requested_start": future_start,
        },
    )

    app.dependency_overrides.clear()
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == BookingErrorCode.NO_AVAILABLE_SERVICE_BAY
    assert "detail" in body


# ---------------------------------------------------------------------------
# T043 — POST /appointments → 201 with correct AppointmentView shape
# ---------------------------------------------------------------------------

async def test_post_appointment_returns_201(client: AsyncClient, app) -> None:
    from src.presentation.appointments import _get_use_case, _get_customer_id

    future_start = datetime.now(tz=timezone.utc) + timedelta(days=1)
    mock_appt = Appointment(
        id=7,
        customer_id=42,
        vehicle_id=1,
        dealership_id=1,
        service_type_id=1,
        service_bay_id=1,
        technician_id=1,
        start_time=future_start,
        end_time=future_start + timedelta(hours=1),
        status=AppointmentStatus.CONFIRMED,
        version=1,
        created_at=future_start,
        updated_at=future_start,
    )

    async def mock_use_case():
        uc = AsyncMock()
        uc.execute.return_value = mock_appt
        return uc

    app.dependency_overrides[_get_use_case] = mock_use_case
    app.dependency_overrides[_get_customer_id] = lambda: 42

    response = await client.post(
        "/api/v1/appointments",
        json={
            "vehicle_id": 1,
            "dealership_id": 1,
            "service_type_id": 1,
            "requested_start": future_start.isoformat(),
        },
    )

    app.dependency_overrides.clear()
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 7
    assert body["status"] == "CONFIRMED"
    assert body["customer_id"] == 42


# ---------------------------------------------------------------------------
# T044 — GET /appointments/{id} → 404-equivalent error for unknown ID
# ---------------------------------------------------------------------------

async def test_get_appointment_not_found_returns_422(client: AsyncClient, app) -> None:
    from src.presentation.appointments import _get_repo, _get_customer_id

    async def mock_repo():
        repo = AsyncMock()
        repo.get_by_id.return_value = None
        return repo

    app.dependency_overrides[_get_repo] = mock_repo
    app.dependency_overrides[_get_customer_id] = lambda: 42

    response = await client.get("/api/v1/appointments/9999")

    app.dependency_overrides.clear()
    assert response.status_code == 422
    assert response.json()["error"] == BookingErrorCode.RESOURCE_NOT_FOUND


# ---------------------------------------------------------------------------
# T045 — Input validation: missing required fields → 422
# ---------------------------------------------------------------------------

async def test_post_appointment_missing_fields_returns_422(client: AsyncClient) -> None:
    response = await client.post("/api/v1/appointments", json={})
    assert response.status_code == 422
