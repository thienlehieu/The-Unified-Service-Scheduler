"""SQLAlchemy model for service bays."""
from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.domains.service_bay import ServiceBay
from src.models import Base


class ServiceBayModel(Base):
    __tablename__ = "service_bays"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dealership_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dealerships.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    __table_args__ = (
        Index("ix_service_bays_active", "dealership_id", postgresql_where="is_active = true"),
    )

    def to_domain(self) -> ServiceBay:
        return ServiceBay(
            id=self.id,
            dealership_id=self.dealership_id,
            name=self.name,
            is_active=self.is_active,
        )

    @classmethod
    def from_domain(cls, service_bay: ServiceBay) -> "ServiceBayModel":
        return cls(
            id=service_bay.id,
            dealership_id=service_bay.dealership_id,
            name=service_bay.name,
            is_active=service_bay.is_active,
        )


__all__ = ["ServiceBayModel"]