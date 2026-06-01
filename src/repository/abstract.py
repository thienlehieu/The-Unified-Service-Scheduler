"""Abstract repository Protocol — use cases depend only on this interface."""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from src.domains.appointment import Appointment
from src.domains.availability import AvailabilityQuery, AvailabilityResult
from src.domains.lookups import (
    Dealership,
    ServiceBay,
    ServiceType,
    Technician,
    Vehicle,
)


@runtime_checkable
class AbstractAppointmentRepository(Protocol):
    """Defines all persistence operations required by appointment use cases."""

    # ------------------------------------------------------------------
    # Reference data (read-only; may be served from cache)
    # ------------------------------------------------------------------

    async def get_service_type(self, service_type_id: int) -> ServiceType | None:
        ...

    async def get_dealership(self, dealership_id: int) -> Dealership | None:
        ...

    async def get_vehicle(self, vehicle_id: int, customer_id: int) -> Vehicle | None:
        """Return vehicle only when it belongs to ``customer_id``, else None."""
        ...

    # ------------------------------------------------------------------
    # Availability — implements the slot-locking query
    # ------------------------------------------------------------------

    async def find_available_resources(
        self,
        query: AvailabilityQuery,
    ) -> AvailabilityResult:
        """
        Within a single serialisable transaction, lock a free service bay and a
        qualified+available technician for the requested window and return them.

        Uses ``SELECT FOR UPDATE SKIP LOCKED`` to guarantee exactly one
        concurrent winner for each time slot.
        """
        ...

    # ------------------------------------------------------------------
    # Appointment CRUD
    # ------------------------------------------------------------------

    async def save(self, appointment: Appointment) -> Appointment:
        """Persist a new appointment and return it with server-assigned fields populated."""
        ...

    async def get_by_id(
        self,
        appointment_id: int,
        customer_id: int,
    ) -> Appointment | None:
        """Return appointment only when it belongs to ``customer_id``, else None."""
        ...


__all__ = ["AbstractAppointmentRepository"]
