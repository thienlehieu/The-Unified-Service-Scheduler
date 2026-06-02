"""Service bay domain entity."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ServiceBay:
    id: int
    dealership_id: int
    name: str
    is_active: bool


__all__ = ["ServiceBay"]