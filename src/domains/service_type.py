"""Service type domain entity."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ServiceType:
    id: int
    name: str
    duration_minutes: int


__all__ = ["ServiceType"]