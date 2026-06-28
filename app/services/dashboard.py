from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.device import DeviceRepository
from app.repositories.measurement import MeasurementRepository
from app.schemas.dashboard import (
    DashboardAnomalySummary,
    DashboardComplianceSummary,
    DashboardCountPercentage,
    DashboardDeviceSummary,
    DashboardFrequencyCompliance,
    DashboardIndicatorsSummary,
    DashboardNumericSummary,
    DashboardPeriodSummary,
    DashboardSummaryResponse,
    DashboardVoltageCompliance,
)
from app.services.errors import DeviceNotFoundError
from app.services.measurement import MeasurementService


class DashboardService:
    def __init__(self, db: AsyncSession) -> None:
        self.device_repository = DeviceRepository(db)
        self.measurement_repository = MeasurementRepository(db)

    async def get_summary(
        self,
        *,
        device_id: str,
        start_at: datetime,
        end_at: datetime,
    ) -> DashboardSummaryResponse:
        device = await self.device_repository.get_by_device_id(device_id)
        if device is None:
            raise DeviceNotFoundError

        latest_measurement = await self.measurement_repository.get_latest_by_device(
            device_db_id=device.id
        )
        row = await self.measurement_repository.summarize_by_period(
            device_db_id=device.id,
            start_at=start_at,
            end_at=end_at,
        )

        total_samples = int(row["total_samples"] or 0)
        voltage_adequate = int(row["voltage_adequate_count"] or 0)
        voltage_precarious = int(row["voltage_precarious_count"] or 0)
        voltage_critical = int(row["voltage_critical_count"] or 0)
        frequency_adequate = int(row["frequency_adequate_count"] or 0)
        frequency_out_of_range = int(row["frequency_out_of_range_count"] or 0)

        anomaly_count = int(row["anomaly_count"] or 0)
        normal_count = int(row["normal_count"] or 0)
        not_evaluated_count = int(row["not_evaluated_count"] or 0)
        known_anomaly_statuses = anomaly_count + normal_count + not_evaluated_count
        unknown_count = max(total_samples - known_anomaly_statuses, 0)
        evaluated_count = anomaly_count + normal_count

        return DashboardSummaryResponse(
            device=DashboardDeviceSummary(
                device_id=device.device_id,
                name=device.name,
                nominal_voltage=device.nominal_voltage,
                is_active=device.is_active,
            ),
            period=DashboardPeriodSummary(start_at=start_at, end_at=end_at),
            latest_measurement=(
                MeasurementService.to_response(latest_measurement, device)
                if latest_measurement is not None
                else None
            ),
            indicators=DashboardIndicatorsSummary(
                total_samples=total_samples,
                voltage_rms=self._numeric_summary(row, "voltage_rms"),
                current_rms=self._numeric_summary(row, "current_rms"),
                frequency_hz=self._numeric_summary(row, "frequency_hz"),
                power_factor=self._numeric_summary(row, "power_factor"),
                apparent_power_va=self._numeric_summary(row, "apparent_power_va"),
                active_power_w=self._numeric_summary(row, "active_power_w"),
            ),
            compliance=DashboardComplianceSummary(
                voltage=DashboardVoltageCompliance(
                    adequate=self._count_percentage(voltage_adequate, total_samples),
                    precarious=self._count_percentage(voltage_precarious, total_samples),
                    critical=self._count_percentage(voltage_critical, total_samples),
                ),
                frequency=DashboardFrequencyCompliance(
                    adequate=self._count_percentage(frequency_adequate, total_samples),
                    out_of_range=self._count_percentage(
                        frequency_out_of_range,
                        total_samples,
                    ),
                ),
            ),
            anomalies=DashboardAnomalySummary(
                anomaly_count=anomaly_count,
                normal_count=normal_count,
                not_evaluated_count=not_evaluated_count,
                unknown_count=unknown_count,
                evaluated_count=evaluated_count,
                anomaly_percentage=self._percentage(anomaly_count, evaluated_count),
                evaluation_coverage_percentage=self._percentage(
                    evaluated_count,
                    total_samples,
                ),
            ),
        )

    @staticmethod
    def _numeric_summary(row: dict[str, Any], prefix: str) -> DashboardNumericSummary:
        return DashboardNumericSummary(
            average=DashboardService._optional_float(row[f"{prefix}_average"]),
            minimum=DashboardService._optional_float(row[f"{prefix}_minimum"]),
            maximum=DashboardService._optional_float(row[f"{prefix}_maximum"]),
        )

    @staticmethod
    def _optional_float(value: object) -> float | None:
        return None if value is None else float(value)

    @staticmethod
    def _percentage(count: int, total: int) -> float:
        return round((count / total) * 100, 2) if total else 0.0

    @classmethod
    def _count_percentage(cls, count: int, total: int) -> DashboardCountPercentage:
        return DashboardCountPercentage(
            count=count,
            percentage=cls._percentage(count, total),
        )
