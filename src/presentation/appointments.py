"""Appointments API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.use_cases.BookAppointment import BookAppointmentUseCase
from src.application.use_cases.GetAppointment import GetAppointmentUseCase
from src.bootstrap import get_db, get_redis
from src.domains.appointment import Appointment
from src.errors import BookingError, BookingErrorCode
from src.presentation.schemas import AppointmentView, BookAppointmentInput
from src.repository.postgres import PostgresAppointmentRepository

router = APIRouter()


# ---------------------------------------------------------------------------
# Dependency — builds the concrete repository + use case
# ---------------------------------------------------------------------------


def _get_repo(
    session: AsyncSession = Depends(get_db),
) -> PostgresAppointmentRepository:
    try:
        redis_client = get_redis()
    except RuntimeError:
        redis_client = None  # type: ignore[assignment]

    from src.config import get_settings

    settings = get_settings()
    return PostgresAppointmentRepository(
        session=session,
        redis=redis_client,
        cache_ttl=settings.cache_ttl_seconds,
    )


def _get_use_case(
    repo: PostgresAppointmentRepository = Depends(_get_repo),
) -> BookAppointmentUseCase:
    return BookAppointmentUseCase(repo)


def _get_customer_id(request: Request) -> int:
    """Extract customer_id from JWT claims stored in request.state by auth middleware."""
    customer_id: int | None = getattr(request.state, "customer_id", None)
    if customer_id is None:
        raise BookingError(
            BookingErrorCode.VALIDATION_ERROR,
            detail="Authentication required: customer identity not found.",
        )
    return customer_id


# ---------------------------------------------------------------------------
# POST /api/v1/appointments
# ---------------------------------------------------------------------------


@router.post("", status_code=status.HTTP_201_CREATED, response_model=AppointmentView)
async def book_appointment(
    body: BookAppointmentInput,
    customer_id: int = Depends(_get_customer_id),
    use_case: BookAppointmentUseCase = Depends(_get_use_case),
) -> AppointmentView:
    appointment: Appointment = await use_case.execute(
        customer_id=customer_id,
        vehicle_id=body.vehicle_id,
        dealership_id=body.dealership_id,
        service_type_id=body.service_type_id,
        requested_start=body.requested_start,
    )
    return _to_view(appointment)


# ---------------------------------------------------------------------------
# GET /api/v1/appointments/{appointment_id}
# ---------------------------------------------------------------------------


@router.get("/{appointment_id}", status_code=status.HTTP_200_OK, response_model=AppointmentView)
async def get_appointment(
    appointment_id: int,
    customer_id: int = Depends(_get_customer_id),
    repo: PostgresAppointmentRepository = Depends(_get_repo),
) -> AppointmentView:
    use_case = GetAppointmentUseCase(repo)
    appointment = await use_case.execute(
        appointment_id=appointment_id, customer_id=customer_id
    )
    return _to_view(appointment)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _to_view(appt: Appointment) -> AppointmentView:
    return AppointmentView(
        id=appt.id,
        customer_id=appt.customer_id,
        vehicle_id=appt.vehicle_id,
        dealership_id=appt.dealership_id,
        service_type_id=appt.service_type_id,
        service_bay_id=appt.service_bay_id,
        technician_id=appt.technician_id,
        start_time=appt.start_time,
        end_time=appt.end_time,
        status=appt.status,
        version=appt.version,
        created_at=appt.created_at,
        updated_at=appt.updated_at,
    )
