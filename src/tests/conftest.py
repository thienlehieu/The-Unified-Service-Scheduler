"""Shared pytest fixtures."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.domains.dealership import Dealership
from src.domains.service_bay import ServiceBay
from src.domains.service_type import ServiceType
from src.domains.technician import Technician
from src.domains.vehicle import Vehicle
from src.repository.fake import FakeAppointmentRepository


@pytest.fixture()
def fake_repo() -> FakeAppointmentRepository:
    repo = FakeAppointmentRepository()

    # Reference data
    repo.add_service_type(ServiceType(id=1, name="Oil Change", duration_minutes=60))
    repo.add_dealership(Dealership(id=1, name="Downtown Auto", timezone="America/New_York"))
    repo.add_vehicle(Vehicle(id=1, customer_id=42, make="Toyota", model="Camry", year=2020))

    # Resources
    repo.add_service_bay(ServiceBay(id=1, dealership_id=1, name="Bay A", is_active=True))
    repo.add_technician(Technician(id=1, dealership_id=1, name="Alice", is_active=True))
    repo.add_qualification(technician_id=1, service_type_id=1)

    return repo


@pytest.fixture()
def future_start() -> datetime:
    return datetime.now(tz=timezone.utc) + timedelta(days=1)
