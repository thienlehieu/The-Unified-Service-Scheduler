"""BookAppointment use case — depends only on AbstractAppointmentRepository Protocol."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from src.domains.appointment import Appointment
from src.domains.availability import AvailabilityQuery
from src.errors import BookingError, BookingErrorCode
from src.repository.abstract import AbstractAppointmentRepository


class BookAppointmentUseCase:
    """Orchestrates the complete booking flow for User Story 1."""

    def __init__(self, repository: AbstractAppointmentRepository) -> None:
        self._repo = repository

    async def execute(
        self,
        *,
        customer_id: int,
        vehicle_id: int,
        dealership_id: int,
        service_type_id: int,
        requested_start: datetime,
    ) -> Appointment:
        """
        Book an appointment:
        1. Validate all referenced resources exist.
        2. Derive the end time from service-type duration.
        3. Atomically lock a service bay + technician.
        4. Persist and return the confirmed appointment.
        """
        now = datetime.now(tz=timezone.utc)

        # --- Temporal validation ---
        if requested_start <= now:
            raise BookingError(BookingErrorCode.INVALID_REQUESTED_TIME)

        # --- Reference-data validation ---
        service_type = await self._repo.get_service_type(service_type_id)
        if service_type is None:
            raise BookingError(BookingErrorCode.RESOURCE_NOT_FOUND)

        dealership = await self._repo.get_dealership(dealership_id)
        if dealership is None:
            raise BookingError(BookingErrorCode.RESOURCE_NOT_FOUND)

        vehicle = await self._repo.get_vehicle(vehicle_id, customer_id)
        if vehicle is None:
            raise BookingError(BookingErrorCode.RESOURCE_NOT_FOUND)

        # --- Time window ---
        requested_end = requested_start + timedelta(minutes=service_type.duration_minutes)

        # --- Atomic resource allocation (SELECT FOR UPDATE SKIP LOCKED) ---
        query = AvailabilityQuery(
            dealership_id=dealership_id,
            service_type_id=service_type_id,
            requested_start=requested_start,
            requested_end=requested_end,
        )
        availability = await self._repo.find_available_resources(query)

        # --- Persist ---
        appointment = Appointment(
            customer_id=customer_id,
            vehicle_id=vehicle_id,
            dealership_id=dealership_id,
            service_type_id=service_type_id,
            service_bay_id=availability.service_bay.id,
            technician_id=availability.technician.id,
            start_time=requested_start,
            end_time=requested_end,
        )
        return await self._repo.save(appointment)
