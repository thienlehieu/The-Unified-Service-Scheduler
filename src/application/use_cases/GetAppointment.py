"""GetAppointment use case — retrieves an appointment by ID for the owning customer."""
from __future__ import annotations

from src.domains.appointment import Appointment
from src.errors import BookingError, BookingErrorCode
from src.repository.abstract import AbstractAppointmentRepository


class GetAppointmentUseCase:
    def __init__(self, repository: AbstractAppointmentRepository) -> None:
        self._repo = repository

    async def execute(self, *, appointment_id: int, customer_id: int) -> Appointment:
        appointment = await self._repo.get_by_id(appointment_id, customer_id)
        if appointment is None:
            raise BookingError(BookingErrorCode.RESOURCE_NOT_FOUND)
        return appointment
