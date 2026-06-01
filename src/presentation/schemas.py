"""Pydantic request/response models for the appointments API."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class BookAppointmentInput(BaseModel):
    vehicle_id: int = Field(..., gt=0)
    dealership_id: int = Field(..., gt=0)
    service_type_id: int = Field(..., gt=0)
    requested_start: datetime = Field(..., description="ISO-8601 datetime with timezone")

    @model_validator(mode="after")
    def start_must_be_aware(self) -> "BookAppointmentInput":
        if self.requested_start.tzinfo is None:
            raise ValueError("requested_start must include timezone information")
        return self


class AppointmentView(BaseModel):
    id: int
    customer_id: int
    vehicle_id: int
    dealership_id: int
    service_type_id: int
    service_bay_id: int
    technician_id: int
    start_time: datetime
    end_time: datetime
    status: str
    version: int
    created_at: datetime | None
    updated_at: datetime | None


__all__ = ["AppointmentView", "BookAppointmentInput"]
