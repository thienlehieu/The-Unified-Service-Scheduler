"""FastAPI application factory."""
from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.bootstrap import bootstrap
from src.config import get_settings
from src.errors import BookingError


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:  # type: ignore[type-arg]
    bootstrap()
    yield


async def booking_error_handler(request: Request, exc: BookingError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"error": exc.code, "detail": exc.detail},
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "INTERNAL_ERROR", "detail": "An unexpected error occurred."},
    )


def _parse_debug_customer_id(raw_customer_id: str | None) -> int | None:
    if raw_customer_id is None:
        return None

    try:
        return int(raw_customer_id)
    except ValueError:
        return None


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="Unified Service Scheduler",
        version="0.1.0",
        description="Automotive service appointment booking API",
        lifespan=lifespan,
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
    )

    @app.middleware("http")
    async def inject_debug_customer_id(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if settings.is_development:
            customer_id = _parse_debug_customer_id(request.headers.get("X-Customer-Id"))
            if customer_id is not None:
                request.state.customer_id = customer_id

        return await call_next(request)

    # CORS — tighten origins for production via environment
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.is_development else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Exception handlers
    app.add_exception_handler(BookingError, booking_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_error_handler)

    # Health check
    @app.get("/health", tags=["health"])
    async def health() -> dict[str, Any]:
        return {"status": "ok", "version": "0.1.0"}

    # Mount versioned API router
    from src.presentation.router import api_router  # noqa: PLC0415

    app.include_router(api_router, prefix="/api/v1")

    return app
