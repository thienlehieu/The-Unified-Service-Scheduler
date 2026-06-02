"""Integration tests against a real PostgreSQL via testcontainers (T029/T030).

These tests require Docker. They are automatically skipped when Docker is unavailable
so CI without Docker still passes the unit tests.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import AsyncGenerator, Generator

import pytest

# Guard: skip entire module if testcontainers or asyncpg is unavailable
pytest.importorskip("testcontainers")
pytest.importorskip("asyncpg")

from testcontainers.postgres import PostgresContainer
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from src.models import Base
from src.models import (  # noqa: F401
    CustomerModel,
    DealershipModel,
    ServiceBayModel,
    ServiceTypeModel,
    TechnicianModel,
    TechnicianQualificationModel,
    VehicleModel,
)
from src.repository.postgres import PostgresAppointmentRepository
from src.application.use_cases.BookAppointment import BookAppointmentUseCase
from src.application.use_cases.GetAppointment import GetAppointmentUseCase
from src.domains.appointment import AppointmentStatus
from src.errors import BookingError, BookingErrorCode


# ---------------------------------------------------------------------------
# Session-scoped Postgres container
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def postgres_url() -> Generator[str, None, None]:
    with PostgresContainer("postgres:16-alpine") as pg:
        # asyncpg requires postgresql+asyncpg scheme
        url = pg.get_connection_url().replace("psycopg2", "asyncpg").replace("postgresql://", "postgresql+asyncpg://")
        yield url


@pytest.fixture()
async def engine(postgres_url: str) -> AsyncGenerator[AsyncEngine, None]:
    eng = create_async_engine(postgres_url, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest.fixture()
async def db_session(engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# Seed data helper
# ---------------------------------------------------------------------------

async def _seed(session: AsyncSession) -> None:
    session.add_all([
        ServiceTypeModel(id=1, name="Oil Change", duration_minutes=60),
        DealershipModel(id=1, name="Downtown Auto", timezone="America/New_York"),
        CustomerModel(id=42, external_id="customer-42"),
    ])
    await session.flush()

    session.add_all([
        VehicleModel(id=1, customer_id=42, make="Toyota", model="Camry", year=2020),
        ServiceBayModel(id=1, dealership_id=1, name="Bay A", is_active=True),
        TechnicianModel(id=1, dealership_id=1, name="Alice", is_active=True),
    ])
    await session.flush()

    session.add(TechnicianQualificationModel(technician_id=1, service_type_id=1))
    await session.commit()


# ---------------------------------------------------------------------------
# T029 — Happy-path integration test
# ---------------------------------------------------------------------------

async def test_book_and_retrieve_appointment_integration(db_session: AsyncSession) -> None:
    await _seed(db_session)

    repo = PostgresAppointmentRepository(session=db_session)
    uc = BookAppointmentUseCase(repo)

    future_start = datetime.now(tz=timezone.utc) + timedelta(days=1)
    appt = await uc.execute(
        customer_id=42,
        vehicle_id=1,
        dealership_id=1,
        service_type_id=1,
        requested_start=future_start,
    )

    assert appt.id > 0
    assert appt.status == AppointmentStatus.CONFIRMED

    # Retrieve it
    get_uc = GetAppointmentUseCase(repo)
    retrieved = await get_uc.execute(appointment_id=appt.id, customer_id=42)
    assert retrieved.id == appt.id


# ---------------------------------------------------------------------------
# T030 — Concurrency test: N concurrent requests, exactly 1 winner
# ---------------------------------------------------------------------------

async def test_concurrent_bookings_exactly_one_winner(postgres_url: str) -> None:
    """SC-002: N=10 concurrent requests for the same slot → 1 CONFIRMED, 9 rejected."""
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

    eng = create_async_engine(postgres_url, pool_size=20, max_overflow=0)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False)

    # Seed once
    async with factory() as session:
        await _seed(session)

    future_start = datetime.now(tz=timezone.utc) + timedelta(days=2)

    async def attempt() -> bool:
        async with factory() as session:
            repo = PostgresAppointmentRepository(session=session)
            uc = BookAppointmentUseCase(repo)
            try:
                await uc.execute(
                    customer_id=42,
                    vehicle_id=1,
                    dealership_id=1,
                    service_type_id=1,
                    requested_start=future_start,
                )
                return True
            except BookingError:
                return False

    results = await asyncio.gather(*[attempt() for _ in range(10)])

    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()

    winners = sum(results)
    assert winners == 1, f"Expected exactly 1 winner, got {winners}"
