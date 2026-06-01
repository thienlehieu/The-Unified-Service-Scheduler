"""Booking domain error codes."""
from __future__ import annotations

from enum import StrEnum


class BookingErrorCode(StrEnum):
    INVALID_REQUESTED_TIME = "INVALID_REQUESTED_TIME"
    INSUFFICIENT_AVAILABILITY_WINDOW = "INSUFFICIENT_AVAILABILITY_WINDOW"
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    NO_AVAILABLE_SERVICE_BAY = "NO_AVAILABLE_SERVICE_BAY"
    NO_QUALIFIED_TECHNICIAN = "NO_QUALIFIED_TECHNICIAN"
    NO_AVAILABLE_TECHNICIAN = "NO_AVAILABLE_TECHNICIAN"
    NO_RESOURCES_AVAILABLE = "NO_RESOURCES_AVAILABLE"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


_MESSAGES: dict[BookingErrorCode, str] = {
    BookingErrorCode.INVALID_REQUESTED_TIME: (
        "The requested start time is in the past. Please choose a future time."
    ),
    BookingErrorCode.INSUFFICIENT_AVAILABILITY_WINDOW: (
        "The service duration would exceed a valid booking window."
    ),
    BookingErrorCode.RESOURCE_NOT_FOUND: (
        "The requested resource was not found or is not accessible."
    ),
    BookingErrorCode.NO_AVAILABLE_SERVICE_BAY: (
        "No service bay is available at the requested dealership for the specified time window."
    ),
    BookingErrorCode.NO_QUALIFIED_TECHNICIAN: (
        "No technician at this dealership is qualified to perform the requested service type."
    ),
    BookingErrorCode.NO_AVAILABLE_TECHNICIAN: (
        "All qualified technicians are busy during the requested time window."
    ),
    BookingErrorCode.NO_RESOURCES_AVAILABLE: (
        "Neither a service bay nor a qualified technician is available for the requested time."
    ),
    BookingErrorCode.VALIDATION_ERROR: (
        "The request body failed schema validation."
    ),
    BookingErrorCode.INTERNAL_ERROR: (
        "An unexpected internal error occurred. Please try again later."
    ),
}


def message_for(code: BookingErrorCode) -> str:
    return _MESSAGES[code]


class BookingError(Exception):
    def __init__(self, code: BookingErrorCode, detail: str | None = None) -> None:
        self.code = code
        self.detail = detail or message_for(code)
        super().__init__(self.detail)


__all__ = ["BookingError", "BookingErrorCode", "message_for"]
