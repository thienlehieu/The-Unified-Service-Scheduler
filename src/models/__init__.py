"""SQLAlchemy declarative base shared by all ORM models."""
from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Import all models so Alembic autogenerate picks them up
from src.models import orm as _orm  # noqa: E402, F401

__all__ = ["Base"]
