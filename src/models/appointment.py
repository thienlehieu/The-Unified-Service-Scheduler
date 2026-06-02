"""SQLAlchemy model for appointments."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.domains.appointment import Appointment, AppointmentStatus
from src.models import Base


class AppointmentModel(Base):
    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False
    )
    vehicle_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("vehicles.id", ondelete="RESTRICT"), nullable=False
    )
    dealership_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dealerships.id", ondelete="RESTRICT"), nullable=False
    )
    service_type_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("service_types.id", ondelete="RESTRICT"), nullable=False
    )
    service_bay_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("service_bays.id", ondelete="RESTRICT"), nullable=False
    )
    technician_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("technicians.id", ondelete="RESTRICT"), nullable=False
    )
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="CONFIRMED")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    __table_args__ = (
        Index(
            "ix_appointments_bay_time_confirmed",
            "service_bay_id",
            "start_time",
            "end_time",
            postgresql_where="status = 'CONFIRMED'",
        ),
        Index(
            "ix_appointments_tech_time_confirmed",
            "technician_id",
            "start_time",
            "end_time",
            postgresql_where="status = 'CONFIRMED'",
        ),
        Index("ix_appointments_customer_id", "customer_id"),
        Index("ix_appointments_dealership_id", "dealership_id"),
    )

    def to_domain(self) -> Appointment:
        return Appointment(
            id=self.id,
            customer_id=self.customer_id,
            vehicle_id=self.vehicle_id,
            dealership_id=self.dealership_id,
            service_type_id=self.service_type_id,
            service_bay_id=self.service_bay_id,
            technician_id=self.technician_id,
            start_time=self.start_time,
            end_time=self.end_time,
            status=AppointmentStatus(self.status),
            version=self.version,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_domain(cls, appointment: Appointment) -> "AppointmentModel":
        return cls(
            customer_id=appointment.customer_id,
            vehicle_id=appointment.vehicle_id,
            dealership_id=appointment.dealership_id,
            service_type_id=appointment.service_type_id,
            service_bay_id=appointment.service_bay_id,
            technician_id=appointment.technician_id,
            start_time=appointment.start_time,
            end_time=appointment.end_time,
            status=appointment.status,
        )


__all__ = ["AppointmentModel"]