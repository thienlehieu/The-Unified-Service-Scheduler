"""SQLAlchemy declarative base shared by all ORM models."""
from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Import all models so Alembic autogenerate picks them up
from src.models.appointment import AppointmentModel  # noqa: E402
from src.models.customer import CustomerModel  # noqa: E402
from src.models.dealership import DealershipModel  # noqa: E402
from src.models.service_bay import ServiceBayModel  # noqa: E402
from src.models.service_type import ServiceTypeModel  # noqa: E402
from src.models.technician import TechnicianModel  # noqa: E402
from src.models.technician_qualification import TechnicianQualificationModel  # noqa: E402
from src.models.vehicle import VehicleModel  # noqa: E402

__all__ = [
    "AppointmentModel",
    "Base",
    "CustomerModel",
    "DealershipModel",
    "ServiceBayModel",
    "ServiceTypeModel",
    "TechnicianModel",
    "TechnicianQualificationModel",
    "VehicleModel",
]
