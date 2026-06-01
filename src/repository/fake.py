"""In-memory fake repository — used in unit tests, zero infrastructure required."""
from __future__ import annotations

from datetime import datetime

from src.domains.appointment import Appointment, AppointmentStatus
from src.domains.availability import AvailabilityQuery, AvailabilityResult
from src.domains.lookups import (
    Dealership,
    ServiceBay,
    ServiceType,
    Technician,
    Vehicle,
)
from src.errors import BookingError, BookingErrorCode


class FakeAppointmentRepository:
    """Implements AbstractAppointmentRepository protocol in-memory."""

    def __init__(self) -> None:
        self._service_types: dict[int, ServiceType] = {}
        self._dealerships: dict[int, Dealership] = {}
        self._vehicles: dict[int, Vehicle] = {}
        self._service_bays: dict[int, ServiceBay] = {}
        self._technicians: dict[int, Technician] = {}
        # (service_bay_id, start, end) -> appointment_id
        self._bay_reservations: list[tuple[int, datetime, datetime]] = []
        # (technician_id, start, end) -> appointment_id
        self._tech_reservations: list[tuple[int, datetime, datetime]] = []
        self._appointments: dict[int, Appointment] = {}
        self._next_id: int = 1

        # technician qualifications: set of (technician_id, service_type_id)
        self._qualifications: set[tuple[int, int]] = set()

    # ------------------------------------------------------------------
    # Builder helpers (for test setup)
    # ------------------------------------------------------------------

    def add_service_type(self, service_type: ServiceType) -> None:
        self._service_types[service_type.id] = service_type

    def add_dealership(self, dealership: Dealership) -> None:
        self._dealerships[dealership.id] = dealership

    def add_vehicle(self, vehicle: Vehicle) -> None:
        self._vehicles[vehicle.id] = vehicle

    def add_service_bay(self, bay: ServiceBay) -> None:
        self._service_bays[bay.id] = bay

    def add_technician(self, tech: Technician) -> None:
        self._technicians[tech.id] = tech

    def add_qualification(self, technician_id: int, service_type_id: int) -> None:
        self._qualifications.add((technician_id, service_type_id))

    # ------------------------------------------------------------------
    # Reference data
    # ------------------------------------------------------------------

    async def get_service_type(self, service_type_id: int) -> ServiceType | None:
        return self._service_types.get(service_type_id)

    async def get_dealership(self, dealership_id: int) -> Dealership | None:
        return self._dealerships.get(dealership_id)

    async def get_vehicle(self, vehicle_id: int, customer_id: int) -> Vehicle | None:
        vehicle = self._vehicles.get(vehicle_id)
        if vehicle is None or vehicle.customer_id != customer_id:
            return None
        return vehicle

    # ------------------------------------------------------------------
    # Availability (simplified deterministic version for unit tests)
    # ------------------------------------------------------------------

    def _is_bay_free(self, bay_id: int, start: datetime, end: datetime) -> bool:
        return not any(
            bay_id == r[0] and r[1] < end and r[2] > start
            for r in self._bay_reservations
        )

    def _is_tech_free(self, tech_id: int, start: datetime, end: datetime) -> bool:
        return not any(
            tech_id == r[0] and r[1] < end and r[2] > start
            for r in self._tech_reservations
        )

    async def find_available_resources(
        self, query: AvailabilityQuery
    ) -> AvailabilityResult:
        # Find a free bay at the dealership
        free_bay: ServiceBay | None = None
        for bay in self._service_bays.values():
            if (
                bay.dealership_id == query.dealership_id
                and bay.is_active
                and self._is_bay_free(bay.id, query.requested_start, query.requested_end)
            ):
                free_bay = bay
                break

        if free_bay is None:
            raise BookingError(BookingErrorCode.NO_AVAILABLE_SERVICE_BAY)

        # Find a free qualified technician at the dealership
        free_tech: Technician | None = None
        for tech in self._technicians.values():
            if (
                tech.dealership_id == query.dealership_id
                and tech.is_active
                and (tech.id, query.service_type_id) in self._qualifications
                and self._is_tech_free(tech.id, query.requested_start, query.requested_end)
            ):
                free_tech = tech
                break

        if free_tech is None:
            raise BookingError(BookingErrorCode.NO_QUALIFIED_TECHNICIAN)

        # Reserve them (optimistic — no real locking in fake)
        self._bay_reservations.append((free_bay.id, query.requested_start, query.requested_end))
        self._tech_reservations.append((free_tech.id, query.requested_start, query.requested_end))

        return AvailabilityResult(service_bay=free_bay, technician=free_tech)

    # ------------------------------------------------------------------
    # Appointment CRUD
    # ------------------------------------------------------------------

    async def save(self, appointment: Appointment) -> Appointment:
        from datetime import timezone

        now = datetime.now(tz=timezone.utc)
        appointment.id = self._next_id
        self._next_id += 1
        appointment.status = AppointmentStatus.CONFIRMED
        appointment.created_at = now
        appointment.updated_at = now
        self._appointments[appointment.id] = appointment
        return appointment

    async def get_by_id(self, appointment_id: int, customer_id: int) -> Appointment | None:
        appt = self._appointments.get(appointment_id)
        if appt is None or appt.customer_id != customer_id:
            return None
        return appt
