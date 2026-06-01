"""Appointment domain entity."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class AppointmentStatus(StrEnum):
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


@dataclass
class Appointment:
    customer_id: int
    vehicle_id: int
    dealership_id: int
    service_type_id: int
    service_bay_id: int
    technician_id: int
    start_time: datetime
    end_time: datetime

    # Server-assigned on persist
    id: int = field(default=0)
    status: AppointmentStatus = field(default=AppointmentStatus.CONFIRMED)
    version: int = field(default=1)
    created_at: datetime | None = field(default=None)
    updated_at: datetime | None = field(default=None)


__all__ = ["Appointment", "AppointmentStatus"]
