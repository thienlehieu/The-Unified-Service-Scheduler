"""Unit tests for US2: Booking rejection scenarios (T031–T035)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.application.use_cases.BookAppointment import BookAppointmentUseCase
from src.domains.service_bay import ServiceBay
from src.domains.service_type import ServiceType
from src.domains.technician import Technician
from src.errors import BookingError, BookingErrorCode
from src.repository.fake import FakeAppointmentRepository


@pytest.fixture()
def use_case(fake_repo: FakeAppointmentRepository) -> BookAppointmentUseCase:
    return BookAppointmentUseCase(fake_repo)


# ---------------------------------------------------------------------------
# T031 — Inactive service bay is not offered
# ---------------------------------------------------------------------------


async def test_inactive_bay_not_used(
    fake_repo: FakeAppointmentRepository, future_start: datetime
) -> None:
    # Mark the only bay as inactive
    fake_repo._service_bays[1] = ServiceBay(
        id=1, dealership_id=1, name="Bay A", is_active=False
    )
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


# ---------------------------------------------------------------------------
# T032 — Inactive technician is not used even if qualified
# ---------------------------------------------------------------------------


async def test_inactive_technician_not_used(
    fake_repo: FakeAppointmentRepository, future_start: datetime
) -> None:
    fake_repo._technicians[1] = Technician(
        id=1, dealership_id=1, name="Alice", is_active=False
    )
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


# ---------------------------------------------------------------------------
# T033 — Second booking in same slot is rejected
# ---------------------------------------------------------------------------


async def test_second_booking_same_slot_rejected(
    fake_repo: FakeAppointmentRepository, future_start: datetime
) -> None:
    uc = BookAppointmentUseCase(fake_repo)

    # First booking succeeds
    appt = await uc.execute(
        customer_id=42,
        vehicle_id=1,
        dealership_id=1,
        service_type_id=1,
        requested_start=future_start,
    )
    assert appt.id > 0

    # Second booking on the same slot fails
    with pytest.raises(BookingError):
        await uc.execute(
            customer_id=42,
            vehicle_id=1,
            dealership_id=1,
            service_type_id=1,
            requested_start=future_start,
        )


# ---------------------------------------------------------------------------
# T034 — Adjacent (non-overlapping) slot is accepted
# ---------------------------------------------------------------------------


async def test_adjacent_slot_succeeds(
    fake_repo: FakeAppointmentRepository, future_start: datetime
) -> None:
    # Add a second bay + technician so parallel non-overlapping bookings work
    from src.domains.service_bay import ServiceBay
    from src.domains.technician import Technician

    fake_repo.add_service_bay(ServiceBay(id=2, dealership_id=1, name="Bay B", is_active=True))
    fake_repo.add_technician(Technician(id=2, dealership_id=1, name="Bob", is_active=True))
    fake_repo.add_qualification(technician_id=2, service_type_id=1)

    uc = BookAppointmentUseCase(fake_repo)

    # First booking: future_start → future_start+60min
    appt1 = await uc.execute(
        customer_id=42,
        vehicle_id=1,
        dealership_id=1,
        service_type_id=1,
        requested_start=future_start,
    )

    # Second booking immediately after: future_start+60min → future_start+120min
    next_slot = future_start + timedelta(minutes=60)
    appt2 = await uc.execute(
        customer_id=42,
        vehicle_id=1,
        dealership_id=1,
        service_type_id=1,
        requested_start=next_slot,
    )

    assert appt1.id != appt2.id
    assert appt2.start_time == next_slot


# ---------------------------------------------------------------------------
# T035 — Unknown vehicle owned by another customer → RESOURCE_NOT_FOUND
# ---------------------------------------------------------------------------


async def test_cross_customer_vehicle_returns_not_found(
    use_case: BookAppointmentUseCase, future_start: datetime
) -> None:
    with pytest.raises(BookingError) as exc_info:
        await use_case.execute(
            customer_id=99,  # vehicle 1 belongs to customer 42
            vehicle_id=1,
            dealership_id=1,
            service_type_id=1,
            requested_start=future_start,
        )
    assert exc_info.value.code == BookingErrorCode.RESOURCE_NOT_FOUND
