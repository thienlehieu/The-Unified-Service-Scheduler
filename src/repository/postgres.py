"""PostgreSQL implementation of AbstractAppointmentRepository.

Uses SELECT FOR UPDATE SKIP LOCKED to guarantee at most one winner per slot.
"""
from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.domains.appointment import Appointment
from src.domains.availability import AvailabilityQuery, AvailabilityResult
from src.domains.lookups import (
    Dealership,
    ServiceBay,
    ServiceType,
    Technician,
    Vehicle,
)
from src.errors import BookingError, BookingErrorCode
from src.models.orm import (
    AppointmentModel,
    DealershipModel,
    ServiceBayModel,
    ServiceTypeModel,
    TechnicianModel,
    TechnicianQualificationModel,
    VehicleModel,
)

try:
    import redis.asyncio as aioredis
    _REDIS_AVAILABLE = True
except ImportError:
    _REDIS_AVAILABLE = False


class PostgresAppointmentRepository:
    """Concrete repository backed by PostgreSQL + optional Redis cache."""

    def __init__(
        self,
        session: AsyncSession,
        redis: "aioredis.Redis | None" = None,  # type: ignore[type-arg]
        cache_ttl: int = 300,
    ) -> None:
        self._session = session
        self._redis = redis
        self._cache_ttl = cache_ttl

    # ------------------------------------------------------------------
    # Reference data (cache-aside)
    # ------------------------------------------------------------------

    async def get_service_type(self, service_type_id: int) -> ServiceType | None:
        cache_key = f"service_type:{service_type_id}"
        if self._redis is not None:
            cached = await self._redis.get(cache_key)
            if cached:
                data = json.loads(cached)
                return ServiceType(**data)

        result = await self._session.execute(
            select(ServiceTypeModel).where(ServiceTypeModel.id == service_type_id)
        )
        row = result.scalar_one_or_none()
        if row is None:
            return None

        domain = row.to_domain()
        if self._redis is not None:
            await self._redis.set(
                cache_key,
                json.dumps({"id": domain.id, "name": domain.name, "duration_minutes": domain.duration_minutes}),
                ex=self._cache_ttl,
            )
        return domain

    async def get_dealership(self, dealership_id: int) -> Dealership | None:
        cache_key = f"dealership:{dealership_id}"
        if self._redis is not None:
            cached = await self._redis.get(cache_key)
            if cached:
                data = json.loads(cached)
                return Dealership(**data)

        result = await self._session.execute(
            select(DealershipModel).where(DealershipModel.id == dealership_id)
        )
        row = result.scalar_one_or_none()
        if row is None:
            return None

        domain = row.to_domain()
        if self._redis is not None:
            await self._redis.set(
                cache_key,
                json.dumps({"id": domain.id, "name": domain.name, "timezone": domain.timezone}),
                ex=self._cache_ttl,
            )
        return domain

    async def get_vehicle(self, vehicle_id: int, customer_id: int) -> Vehicle | None:
        result = await self._session.execute(
            select(VehicleModel).where(
                VehicleModel.id == vehicle_id,
                VehicleModel.customer_id == customer_id,
            )
        )
        row = result.scalar_one_or_none()
        return row.to_domain() if row else None

    # ------------------------------------------------------------------
    # Availability — SELECT FOR UPDATE SKIP LOCKED
    # ------------------------------------------------------------------

    async def find_available_resources(
        self, query: AvailabilityQuery
    ) -> AvailabilityResult:
        """
        Lock a free service bay AND a qualified, available technician atomically.

        Both SELECTs use SKIP LOCKED so concurrent transactions skip rows already
        locked by another winner, guaranteeing exactly one winner per slot.

        This must be called inside an active transaction (the session's autobegin
        transaction is sufficient when the caller commits right after save()).
        """
        # --- Free service bay ---
        bay_sql = text(
            """
            SELECT sb.id, sb.dealership_id, sb.name, sb.is_active
            FROM service_bays sb
            WHERE sb.dealership_id = :dealership_id
              AND sb.is_active = true
              AND NOT EXISTS (
                  SELECT 1
                  FROM appointments a
                  WHERE a.service_bay_id = sb.id
                    AND a.status = 'CONFIRMED'
                    AND a.start_time < :end_time
                    AND a.end_time > :start_time
              )
            LIMIT 1
            FOR UPDATE SKIP LOCKED
            """
        )
        bay_result = await self._session.execute(
            bay_sql,
            {
                "dealership_id": query.dealership_id,
                "start_time": query.requested_start,
                "end_time": query.requested_end,
            },
        )
        bay_row = bay_result.mappings().first()
        if bay_row is None:
            raise BookingError(BookingErrorCode.NO_AVAILABLE_SERVICE_BAY)

        free_bay = ServiceBay(
            id=bay_row["id"],
            dealership_id=bay_row["dealership_id"],
            name=bay_row["name"],
            is_active=bay_row["is_active"],
        )

        # --- Check any technician is qualified ---
        qual_check_sql = text(
            """
            SELECT 1
            FROM technician_qualifications tq
            JOIN technicians t ON t.id = tq.technician_id
            WHERE t.dealership_id = :dealership_id
              AND t.is_active = true
              AND tq.service_type_id = :service_type_id
            LIMIT 1
            """
        )
        qual_result = await self._session.execute(
            qual_check_sql,
            {"dealership_id": query.dealership_id, "service_type_id": query.service_type_id},
        )
        if qual_result.first() is None:
            raise BookingError(BookingErrorCode.NO_QUALIFIED_TECHNICIAN)

        # --- Free qualified technician ---
        tech_sql = text(
            """
            SELECT t.id, t.dealership_id, t.name, t.is_active
            FROM technicians t
            JOIN technician_qualifications tq ON tq.technician_id = t.id
            WHERE t.dealership_id = :dealership_id
              AND t.is_active = true
              AND tq.service_type_id = :service_type_id
              AND NOT EXISTS (
                  SELECT 1
                  FROM appointments a
                  WHERE a.technician_id = t.id
                    AND a.status = 'CONFIRMED'
                    AND a.start_time < :end_time
                    AND a.end_time > :start_time
              )
            LIMIT 1
            FOR UPDATE SKIP LOCKED
            """
        )
        tech_result = await self._session.execute(
            tech_sql,
            {
                "dealership_id": query.dealership_id,
                "service_type_id": query.service_type_id,
                "start_time": query.requested_start,
                "end_time": query.requested_end,
            },
        )
        tech_row = tech_result.mappings().first()
        if tech_row is None:
            raise BookingError(BookingErrorCode.NO_AVAILABLE_TECHNICIAN)

        free_tech = Technician(
            id=tech_row["id"],
            dealership_id=tech_row["dealership_id"],
            name=tech_row["name"],
            is_active=tech_row["is_active"],
        )

        return AvailabilityResult(service_bay=free_bay, technician=free_tech)

    # ------------------------------------------------------------------
    # Appointment CRUD
    # ------------------------------------------------------------------

    async def save(self, appointment: Appointment) -> Appointment:
        row = AppointmentModel.from_domain(appointment)
        self._session.add(row)
        await self._session.flush()   # assigns the DB-generated id
        await self._session.commit()
        return row.to_domain()

    async def get_by_id(self, appointment_id: int, customer_id: int) -> Appointment | None:
        result = await self._session.execute(
            select(AppointmentModel).where(
                AppointmentModel.id == appointment_id,
                AppointmentModel.customer_id == customer_id,
            )
        )
        row = result.scalar_one_or_none()
        return row.to_domain() if row else None
