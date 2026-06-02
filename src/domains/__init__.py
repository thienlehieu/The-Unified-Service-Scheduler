"""Domain package — pure Python dataclasses, zero ORM/FastAPI imports."""

from src.domains.dealership import Dealership
from src.domains.service_bay import ServiceBay
from src.domains.service_type import ServiceType
from src.domains.technician import Technician
from src.domains.vehicle import Vehicle

__all__ = ["Dealership", "ServiceBay", "ServiceType", "Technician", "Vehicle"]
