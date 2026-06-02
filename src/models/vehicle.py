"""SQLAlchemy model for vehicles."""
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.domains.vehicle import Vehicle
from src.models import Base


class VehicleModel(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False
    )
    make: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)

    def to_domain(self) -> Vehicle:
        return Vehicle(
            id=self.id,
            customer_id=self.customer_id,
            make=self.make,
            model=self.model,
            year=self.year,
        )

    @classmethod
    def from_domain(cls, vehicle: Vehicle) -> "VehicleModel":
        return cls(
            id=vehicle.id,
            customer_id=vehicle.customer_id,
            make=vehicle.make,
            model=vehicle.model,
            year=vehicle.year,
        )


__all__ = ["VehicleModel"]