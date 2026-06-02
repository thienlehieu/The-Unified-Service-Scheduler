"""SQLAlchemy model for technicians."""
from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.domains.technician import Technician
from src.models import Base


class TechnicianModel(Base):
    __tablename__ = "technicians"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dealership_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dealerships.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    qualifications: Mapped[list["TechnicianQualificationModel"]] = relationship(
        back_populates="technician", lazy="selectin"
    )

    __table_args__ = (
        Index(
            "ix_technicians_active",
            "dealership_id",
            postgresql_where="is_active = true",
        ),
    )

    def to_domain(self) -> Technician:
        return Technician(
            id=self.id,
            dealership_id=self.dealership_id,
            name=self.name,
            is_active=self.is_active,
        )

    @classmethod
    def from_domain(cls, technician: Technician) -> "TechnicianModel":
        return cls(
            id=technician.id,
            dealership_id=technician.dealership_id,
            name=technician.name,
            is_active=technician.is_active,
        )


from src.models.technician_qualification import TechnicianQualificationModel  # noqa: E402

__all__ = ["TechnicianModel"]