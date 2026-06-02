"""Vehicle domain entity."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Vehicle:
    id: int
    customer_id: int
    make: str
    model: str
    year: int


__all__ = ["Vehicle"]