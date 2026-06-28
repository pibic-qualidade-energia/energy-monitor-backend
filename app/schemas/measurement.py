from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class VoltageStatus(StrEnum):
    ADEQUATE = "adequate"
    PRECARIOUS = "precarious"
    CRITICAL = "critical"


class FrequencyStatus(StrEnum):
    ADEQUATE = "adequate"
    OUT_OF_RANGE = "out_of_range"


class AnomalyStatus(StrEnum):
    NOT_EVALUATED = "not_evaluated"


class MeasurementCreate(BaseModel):
    device_id: str = Field(min_length=3, max_length=100)
    sequence: int = Field(ge=0)
    measured_at: datetime
    voltage_rms: float = Field(ge=0, le=1000)
    current_rms: float = Field(ge=0, le=10000)
    frequency_hz: float = Field(gt=0, le=100)
    phase_angle_deg: float = Field(ge=-180, le=180)
    firmware_version: str | None = Field(default=None, max_length=50)

    @field_validator("measured_at")
    @classmethod
    def measured_at_must_have_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("measured_at deve conter o fuso horário.")
        return value


class MeasurementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    device_id: str
    sequence: int
    measured_at: datetime
    voltage_rms: float
    current_rms: float
    frequency_hz: float
    phase_angle_deg: float
    power_factor: float
    apparent_power_va: float
    active_power_w: float
    voltage_status: VoltageStatus
    frequency_status: FrequencyStatus
    anomaly_status: AnomalyStatus
    firmware_version: str | None
    created_at: datetime
