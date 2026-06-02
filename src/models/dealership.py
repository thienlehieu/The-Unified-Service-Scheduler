"""SQLAlchemy model for dealerships."""
from __future__ import annotations

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.domains.dealership import Dealership
from src.models import Base


class DealershipModel(Base):
    __tablename__ = "dealerships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)

    def to_domain(self) -> Dealership:
        return Dealership(id=self.id, name=self.name, timezone=self.timezone)

    @classmethod
    def from_domain(cls, dealership: Dealership) -> "DealershipModel":
        return cls(
            id=dealership.id,
            name=dealership.name,
            timezone=dealership.timezone,
        )


__all__ = ["DealershipModel"]