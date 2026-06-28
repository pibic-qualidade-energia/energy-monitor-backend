from datetime import datetime

from pydantic import BaseModel

from app.schemas.measurement import MeasurementResponse


class DashboardDeviceSummary(BaseModel):
    device_id: str
    name: str | None
    nominal_voltage: int
    is_active: bool


class DashboardPeriodSummary(BaseModel):
    start_at: datetime
    end_at: datetime


class DashboardNumericSummary(BaseModel):
    average: float | None
    minimum: float | None
    maximum: float | None


class DashboardIndicatorsSummary(BaseModel):
    total_samples: int
    voltage_rms: DashboardNumericSummary
    current_rms: DashboardNumericSummary
    frequency_hz: DashboardNumericSummary
    power_factor: DashboardNumericSummary
    apparent_power_va: DashboardNumericSummary
    active_power_w: DashboardNumericSummary


class DashboardCountPercentage(BaseModel):
    count: int
    percentage: float


class DashboardVoltageCompliance(BaseModel):
    adequate: DashboardCountPercentage
    precarious: DashboardCountPercentage
    critical: DashboardCountPercentage


class DashboardFrequencyCompliance(BaseModel):
    adequate: DashboardCountPercentage
    out_of_range: DashboardCountPercentage


class DashboardComplianceSummary(BaseModel):
    voltage: DashboardVoltageCompliance
    frequency: DashboardFrequencyCompliance


class DashboardAnomalySummary(BaseModel):
    anomaly_count: int
    normal_count: int
    not_evaluated_count: int
    unknown_count: int
    evaluated_count: int
    anomaly_percentage: float
    evaluation_coverage_percentage: float


class DashboardSummaryResponse(BaseModel):
    device: DashboardDeviceSummary
    period: DashboardPeriodSummary
    latest_measurement: MeasurementResponse | None
    indicators: DashboardIndicatorsSummary
    compliance: DashboardComplianceSummary
    anomalies: DashboardAnomalySummary
