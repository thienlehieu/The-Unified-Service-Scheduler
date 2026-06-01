"""Unit tests for US3: Appointment retrieval (T036–T040)."""
from __future__ import annotations

from datetime import datetime

import pytest

from src.application.use_cases.BookAppointment import BookAppointmentUseCase
from src.application.use_cases.GetAppointment import GetAppointmentUseCase
from src.errors import BookingError, BookingErrorCode
from src.repository.fake import FakeAppointmentRepository


@pytest.fixture()
async def booked_appointment_id(
    fake_repo: FakeAppointmentRepository, future_start: datetime
) -> int:
    uc = BookAppointmentUseCase(fake_repo)
    appt = await uc.execute(
        customer_id=42,
        vehicle_id=1,
        dealership_id=1,
        service_type_id=1,
        requested_start=future_start,
    )
    return appt.id


# ---------------------------------------------------------------------------
# T036 — Happy path: owner retrieves own appointment
# ---------------------------------------------------------------------------


async def test_get_appointment_by_owner(
    fake_repo: FakeAppointmentRepository,
    booked_appointment_id: int,
) -> None:
    uc = GetAppointmentUseCase(fake_repo)
    appt = await uc.execute(appointment_id=booked_appointment_id, customer_id=42)
    assert appt.id == booked_appointment_id
    assert appt.customer_id == 42


# ---------------------------------------------------------------------------
# T037 — Non-existent ID → RESOURCE_NOT_FOUND (not 403)
# ---------------------------------------------------------------------------


async def test_get_nonexistent_appointment_raises_not_found(
    fake_repo: FakeAppointmentRepository,
) -> None:
    uc = GetAppointmentUseCase(fake_repo)
    with pytest.raises(BookingError) as exc_info:
        await uc.execute(appointment_id=9999, customer_id=42)
    assert exc_info.value.code == BookingErrorCode.RESOURCE_NOT_FOUND


# ---------------------------------------------------------------------------
# T038 — Cross-customer access → same RESOURCE_NOT_FOUND (FR-012)
# ---------------------------------------------------------------------------


async def test_cross_customer_get_returns_not_found(
    fake_repo: FakeAppointmentRepository,
    booked_appointment_id: int,
) -> None:
    uc = GetAppointmentUseCase(fake_repo)
    with pytest.raises(BookingError) as exc_info:
        # customer 99 tries to read customer 42's appointment
        await uc.execute(appointment_id=booked_appointment_id, customer_id=99)
    assert exc_info.value.code == BookingErrorCode.RESOURCE_NOT_FOUND


# ---------------------------------------------------------------------------
# T039 — Retrieved appointment contains all expected fields
# ---------------------------------------------------------------------------


async def test_get_appointment_fields_complete(
    fake_repo: FakeAppointmentRepository,
    booked_appointment_id: int,
    future_start: datetime,
) -> None:
    from datetime import timedelta

    uc = GetAppointmentUseCase(fake_repo)
    appt = await uc.execute(appointment_id=booked_appointment_id, customer_id=42)

    assert appt.vehicle_id == 1
    assert appt.dealership_id == 1
    assert appt.service_type_id == 1
    assert appt.start_time == future_start
    assert appt.end_time == future_start + timedelta(minutes=60)
    assert appt.service_bay_id == 1
    assert appt.technician_id == 1


# ---------------------------------------------------------------------------
# T040 — Repo directly: get_by_id with wrong customer returns None (not exception)
# ---------------------------------------------------------------------------


async def test_repo_get_by_id_wrong_customer_returns_none(
    fake_repo: FakeAppointmentRepository,
    booked_appointment_id: int,
) -> None:
    result = await fake_repo.get_by_id(
        appointment_id=booked_appointment_id, customer_id=99
    )
    assert result is None
