"""Unit tests for US1: Book an appointment (TDD, T015/T016)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.application.use_cases.BookAppointment import BookAppointmentUseCase
from src.domains.appointment import AppointmentStatus
from src.errors import BookingError, BookingErrorCode
from src.repository.fake import FakeAppointmentRepository


@pytest.fixture()
def use_case(fake_repo: FakeAppointmentRepository) -> BookAppointmentUseCase:
    return BookAppointmentUseCase(fake_repo)


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------


async def test_book_appointment_returns_confirmed(
    use_case: BookAppointmentUseCase, future_start: datetime
) -> None:
    appointment = await use_case.execute(
        customer_id=42,
        vehicle_id=1,
        dealership_id=1,
        service_type_id=1,
        requested_start=future_start,
    )

    assert appointment.id > 0
    assert appointment.status == AppointmentStatus.CONFIRMED
    assert appointment.customer_id == 42
    assert appointment.vehicle_id == 1
    assert appointment.service_bay_id == 1
    assert appointment.technician_id == 1
    assert appointment.end_time == future_start + timedelta(minutes=60)


# ---------------------------------------------------------------------------
# Temporal validation
# ---------------------------------------------------------------------------


async def test_past_start_raises_invalid_requested_time(
    use_case: BookAppointmentUseCase,
) -> None:
    past = datetime.now(tz=timezone.utc) - timedelta(minutes=1)
    with pytest.raises(BookingError) as exc_info:
        await use_case.execute(
            customer_id=42,
            vehicle_id=1,
            dealership_id=1,
            service_type_id=1,
            requested_start=past,
        )
    assert exc_info.value.code == BookingErrorCode.INVALID_REQUESTED_TIME


# ---------------------------------------------------------------------------
# Reference-data validation
# ---------------------------------------------------------------------------


async def test_unknown_service_type_raises_resource_not_found(
    use_case: BookAppointmentUseCase, future_start: datetime
) -> None:
    with pytest.raises(BookingError) as exc_info:
        await use_case.execute(
            customer_id=42,
            vehicle_id=1,
            dealership_id=1,
            service_type_id=999,  # does not exist
            requested_start=future_start,
        )
    assert exc_info.value.code == BookingErrorCode.RESOURCE_NOT_FOUND


async def test_unknown_dealership_raises_resource_not_found(
    use_case: BookAppointmentUseCase, future_start: datetime
) -> None:
    with pytest.raises(BookingError) as exc_info:
        await use_case.execute(
            customer_id=42,
            vehicle_id=1,
            dealership_id=999,  # does not exist
            service_type_id=1,
            requested_start=future_start,
        )
    assert exc_info.value.code == BookingErrorCode.RESOURCE_NOT_FOUND


async def test_vehicle_belonging_to_other_customer_raises_resource_not_found(
    use_case: BookAppointmentUseCase, future_start: datetime
) -> None:
    with pytest.raises(BookingError) as exc_info:
        await use_case.execute(
            customer_id=99,  # wrong customer
            vehicle_id=1,
            dealership_id=1,
            service_type_id=1,
            requested_start=future_start,
        )
    assert exc_info.value.code == BookingErrorCode.RESOURCE_NOT_FOUND


# ---------------------------------------------------------------------------
# Resource availability
# ---------------------------------------------------------------------------


async def test_no_service_bay_raises_error(
    fake_repo: FakeAppointmentRepository, future_start: datetime
) -> None:
    # Remove the only bay
    fake_repo._service_bays.clear()
    uc = BookAppointmentUseCase(fake_repo)

    with pytest.raises(BookingError) as exc_info:
        await uc.execute(
            customer_id=42,
            vehicle_id=1,
            dealership_id=1,
            service_type_id=1,
            requested_start=future_start,
        )
    assert exc_info.value.code == BookingErrorCode.NO_AVAILABLE_SERVICE_BAY


async def test_no_qualified_technician_raises_error(
    fake_repo: FakeAppointmentRepository, future_start: datetime
) -> None:
    # Remove qualification
    fake_repo._qualifications.clear()
    uc = BookAppointmentUseCase(fake_repo)

    with pytest.raises(BookingError) as exc_info:
        await uc.execute(
            customer_id=42,
            vehicle_id=1,
            dealership_id=1,
            service_type_id=1,
            requested_start=future_start,
        )
    assert exc_info.value.code == BookingErrorCode.NO_QUALIFIED_TECHNICIAN


async def test_double_booking_same_slot_second_request_rejected(
    fake_repo: FakeAppointmentRepository, future_start: datetime
) -> None:
    """Two requests for the same slot: only one succeeds."""
    uc = BookAppointmentUseCase(fake_repo)

    appt1 = await uc.execute(
        customer_id=42,
        vehicle_id=1,
        dealership_id=1,
        service_type_id=1,
        requested_start=future_start,
    )
    assert appt1.status == AppointmentStatus.CONFIRMED

    with pytest.raises(BookingError):
        await uc.execute(
            customer_id=42,
            vehicle_id=1,
            dealership_id=1,
            service_type_id=1,
            requested_start=future_start,
        )
