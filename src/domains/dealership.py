"""Dealership domain entity."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Dealership:
    id: int
    name: str
    timezone: str


__all__ = ["Dealership"]