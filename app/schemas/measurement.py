from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class VoltageStatus(StrEnum):
    ADEQUATE = "adequate"
    PRECARIOUS = "precarious"
    CRITICAL = "critical"


class FrequencyStatus(StrEnum):
    ADEQUATE = "adequate"
    OUT_OF_RANGE = "out_of_range"


class AnomalyStatus(StrEnum):
    NOT_EVALUATED = "not_evaluated"
    NORMAL = "normal"
    ANOMALY = "anomaly"


class MeasurementSortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


class AggregationInterval(StrEnum):
    TEN_MINUTES = "10m"
    HOUR = "1h"
    DAY = "1d"


class MeasurementBatchItemStatus(StrEnum):
    CREATED = "created"
    DUPLICATE = "duplicate"


class MeasurementPayloadBase(BaseModel):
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


class MeasurementCreate(MeasurementPayloadBase):
    device_id: str = Field(min_length=3, max_length=100)


class MeasurementBatchItem(MeasurementPayloadBase):
    pass


class MeasurementBatchCreate(BaseModel):
    device_id: str = Field(min_length=3, max_length=100)
    measurements: list[MeasurementBatchItem] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def sequences_must_be_unique(self) -> "MeasurementBatchCreate":
        sequences = [measurement.sequence for measurement in self.measurements]
        if len(sequences) != len(set(sequences)):
            raise ValueError("Cada sequence deve aparecer apenas uma vez no lote.")
        return self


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


class MeasurementBatchItemResponse(BaseModel):
    sequence: int
    status: MeasurementBatchItemStatus
    measurement: MeasurementResponse


class MeasurementBatchResponse(BaseModel):
    device_id: str
    received_count: int
    created_count: int
    duplicate_count: int
    items: list[MeasurementBatchItemResponse]


class MeasurementPageResponse(BaseModel):
    items: list[MeasurementResponse]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_next: bool
    has_previous: bool


class NumericAggregate(BaseModel):
    average: float
    minimum: float
    maximum: float


class VoltageStatusCounts(BaseModel):
    adequate: int
    precarious: int
    critical: int


class FrequencyStatusCounts(BaseModel):
    adequate: int
    out_of_range: int


class MeasurementAggregateItem(BaseModel):
    bucket_start: datetime
    bucket_end: datetime
    sample_count: int
    voltage_rms: NumericAggregate
    current_rms: NumericAggregate
    frequency_hz: NumericAggregate
    power_factor: NumericAggregate
    apparent_power_va: NumericAggregate
    active_power_w: NumericAggregate
    voltage_status_counts: VoltageStatusCounts
    frequency_status_counts: FrequencyStatusCounts


class MeasurementAggregateResponse(BaseModel):
    device_id: str
    interval: AggregationInterval
    timezone: str
    start_at: datetime
    end_at: datetime
    total_buckets: int
    total_samples: int
    items: list[MeasurementAggregateItem]
