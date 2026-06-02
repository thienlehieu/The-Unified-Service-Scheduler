"""SQLAlchemy model for service types."""
from __future__ import annotations

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.domains.service_type import ServiceType
from src.models import Base


class ServiceTypeModel(Base):
    __tablename__ = "service_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)

    def to_domain(self) -> ServiceType:
        return ServiceType(
            id=self.id,
            name=self.name,
            duration_minutes=self.duration_minutes,
        )

    @classmethod
    def from_domain(cls, service_type: ServiceType) -> "ServiceTypeModel":
        return cls(
            id=service_type.id,
            name=service_type.name,
            duration_minutes=service_type.duration_minutes,
        )


__all__ = ["ServiceTypeModel"]