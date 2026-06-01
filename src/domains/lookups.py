"""Reference-data domain entities (lookups)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ServiceType:
    id: int
    name: str
    duration_minutes: int


@dataclass(frozen=True)
class Dealership:
    id: int
    name: str
    timezone: str


@dataclass(frozen=True)
class Vehicle:
    id: int
    customer_id: int
    make: str
    model: str
    year: int


@dataclass(frozen=True)
class ServiceBay:
    id: int
    dealership_id: int
    name: str
    is_active: bool


@dataclass(frozen=True)
class Technician:
    id: int
    dealership_id: int
    name: str
    is_active: bool


__all__ = ["Dealership", "ServiceBay", "ServiceType", "Technician", "Vehicle"]
