"""SQLAlchemy model for technician qualifications."""
from __future__ import annotations

from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models import Base


class TechnicianQualificationModel(Base):
    __tablename__ = "technician_qualifications"

    technician_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("technicians.id", ondelete="CASCADE"), primary_key=True
    )
    service_type_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("service_types.id", ondelete="CASCADE"), primary_key=True
    )

    technician: Mapped["TechnicianModel"] = relationship(back_populates="qualifications")


from src.models.technician import TechnicianModel  # noqa: E402

__all__ = ["TechnicianQualificationModel"]