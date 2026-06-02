"""Availability query/result value objects."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from src.domains.service_bay import ServiceBay
from src.domains.technician import Technician


@dataclass(frozen=True)
class AvailabilityQuery:
    dealership_id: int
    service_type_id: int
    requested_start: datetime
    requested_end: datetime


@dataclass(frozen=True)
class AvailabilityResult:
    service_bay: ServiceBay
    technician: Technician


__all__ = ["AvailabilityQuery", "AvailabilityResult"]
