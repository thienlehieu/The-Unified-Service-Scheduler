"""SQLAlchemy ORM models for all domain entities."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.domains.appointment import Appointment, AppointmentStatus
from src.domains.lookups import (
    Dealership,
    ServiceBay,
    ServiceType,
    Technician,
    Vehicle,
)
from src.models import Base


# ---------------------------------------------------------------------------
# Reference tables
# ---------------------------------------------------------------------------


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
    def from_domain(cls, st: ServiceType) -> "ServiceTypeModel":
        return cls(id=st.id, name=st.name, duration_minutes=st.duration_minutes)


class DealershipModel(Base):
    __tablename__ = "dealerships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)

    def to_domain(self) -> Dealership:
        return Dealership(id=self.id, name=self.name, timezone=self.timezone)

    @classmethod
    def from_domain(cls, d: Dealership) -> "DealershipModel":
        return cls(id=d.id, name=d.name, timezone=d.timezone)


class CustomerModel(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)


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
    def from_domain(cls, v: Vehicle) -> "VehicleModel":
        return cls(
            id=v.id, customer_id=v.customer_id, make=v.make, model=v.model, year=v.year
        )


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
    def from_domain(cls, b: ServiceBay) -> "ServiceBayModel":
        return cls(
            id=b.id, dealership_id=b.dealership_id, name=b.name, is_active=b.is_active
        )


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
    def from_domain(cls, t: Technician) -> "TechnicianModel":
        return cls(
            id=t.id, dealership_id=t.dealership_id, name=t.name, is_active=t.is_active
        )


class TechnicianQualificationModel(Base):
    __tablename__ = "technician_qualifications"

    technician_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("technicians.id", ondelete="CASCADE"), primary_key=True
    )
    service_type_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("service_types.id", ondelete="CASCADE"), primary_key=True
    )

    technician: Mapped[TechnicianModel] = relationship(back_populates="qualifications")


# ---------------------------------------------------------------------------
# Appointment
# ---------------------------------------------------------------------------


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
        # Partial index: prevent overlapping confirmed bay bookings
        Index(
            "ix_appointments_bay_time_confirmed",
            "service_bay_id",
            "start_time",
            "end_time",
            postgresql_where="status = 'CONFIRMED'",
        ),
        # Partial index: prevent overlapping confirmed technician bookings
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
    def from_domain(cls, appt: Appointment) -> "AppointmentModel":
        return cls(
            customer_id=appt.customer_id,
            vehicle_id=appt.vehicle_id,
            dealership_id=appt.dealership_id,
            service_type_id=appt.service_type_id,
            service_bay_id=appt.service_bay_id,
            technician_id=appt.technician_id,
            start_time=appt.start_time,
            end_time=appt.end_time,
            status=appt.status,
        )
