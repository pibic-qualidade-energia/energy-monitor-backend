from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import ApiKeyService
from app.models.device import Device
from app.models.measurement import Measurement
from app.repositories.device import DeviceRepository
from app.repositories.measurement import MeasurementRepository
from app.schemas.measurement import (
    AggregationInterval,
    AnomalyStatus,
    FrequencyStatusCounts,
    MeasurementAggregateItem,
    MeasurementAggregateResponse,
    MeasurementCreate,
    MeasurementResponse,
    MeasurementSortOrder,
    NumericAggregate,
    VoltageStatusCounts,
)
from app.services.electrical_metrics import ElectricalMetricsService
from app.services.errors import (
    DeviceInactiveError,
    DeviceNotFoundError,
    DuplicateMeasurementError,
    InvalidApiKeyError,
    MeasurementNotFoundError,
)


class MeasurementService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.device_repository = DeviceRepository(db)
        self.measurement_repository = MeasurementRepository(db)
        self.settings = get_settings()

    @staticmethod
    def to_response(measurement: Measurement, device: Device) -> MeasurementResponse:
        return MeasurementResponse(
            id=measurement.id,
            device_id=device.device_id,
            sequence=measurement.sequence,
            measured_at=measurement.measured_at,
            voltage_rms=float(measurement.voltage_rms),
            current_rms=float(measurement.current_rms),
            frequency_hz=float(measurement.frequency_hz),
            phase_angle_deg=float(measurement.phase_angle_deg),
            power_factor=float(measurement.power_factor),
            apparent_power_va=float(measurement.apparent_power_va),
            active_power_w=float(measurement.active_power_w),
            voltage_status=measurement.voltage_status,
            frequency_status=measurement.frequency_status,
            anomaly_status=measurement.anomaly_status,
            firmware_version=measurement.firmware_version,
            created_at=measurement.created_at,
        )

    async def create(
        self,
        payload: MeasurementCreate,
        api_key: str,
    ) -> tuple[Measurement, Device]:
        device = await self.device_repository.get_by_device_id(payload.device_id)
        if device is None:
            raise DeviceNotFoundError
        if not ApiKeyService.verify(
            api_key,
            device.api_key_hash,
            self.settings.api_key_pepper,
        ):
            raise InvalidApiKeyError
        if not device.is_active:
            raise DeviceInactiveError

        duplicate = await self.measurement_repository.get_by_device_and_sequence(
            device_id=device.id,
            sequence=payload.sequence,
        )
        if duplicate is not None:
            raise DuplicateMeasurementError

        metrics = ElectricalMetricsService.calculate(
            voltage_rms=payload.voltage_rms,
            current_rms=payload.current_rms,
            frequency_hz=payload.frequency_hz,
            phase_angle_deg=payload.phase_angle_deg,
            nominal_voltage=device.nominal_voltage,
        )

        try:
            measurement = await self.measurement_repository.create(
                device_id=device.id,
                sequence=payload.sequence,
                measured_at=payload.measured_at,
                voltage_rms=Decimal(str(payload.voltage_rms)),
                current_rms=Decimal(str(payload.current_rms)),
                frequency_hz=Decimal(str(payload.frequency_hz)),
                phase_angle_deg=Decimal(str(payload.phase_angle_deg)),
                power_factor=Decimal(str(metrics.power_factor)),
                apparent_power_va=Decimal(str(metrics.apparent_power_va)),
                active_power_w=Decimal(str(metrics.active_power_w)),
                voltage_status=metrics.voltage_status.value,
                frequency_status=metrics.frequency_status.value,
                anomaly_status=AnomalyStatus.NOT_EVALUATED.value,
                firmware_version=payload.firmware_version,
            )
            await self.db.commit()
            await self.db.refresh(measurement)
        except IntegrityError as exc:
            await self.db.rollback()
            raise DuplicateMeasurementError from exc

        return measurement, device

    async def list(
        self,
        *,
        device_id: str | None,
        start_at: datetime | None,
        end_at: datetime | None,
        page: int,
        page_size: int,
        sort_order: MeasurementSortOrder,
    ) -> tuple[list[tuple[Measurement, Device]], int]:
        return await self.measurement_repository.list_with_devices(
            device_id=device_id,
            start_at=start_at,
            end_at=end_at,
            page=page,
            page_size=page_size,
            sort_order=sort_order,
        )

    async def aggregate(
        self,
        *,
        device_id: str,
        start_at: datetime,
        end_at: datetime,
        interval: AggregationInterval,
        timezone_name: str,
    ) -> MeasurementAggregateResponse:
        device = await self.device_repository.get_by_device_id(device_id)
        if device is None:
            raise DeviceNotFoundError

        rows = await self.measurement_repository.aggregate_by_period(
            device_db_id=device.id,
            start_at=start_at,
            end_at=end_at,
            interval=interval,
            timezone_name=timezone_name,
        )

        items = [
            MeasurementAggregateItem(
                bucket_start=row["bucket_start"],
                bucket_end=row["bucket_end"],
                sample_count=int(row["sample_count"]),
                voltage_rms=self._numeric_aggregate(row, "voltage_rms"),
                current_rms=self._numeric_aggregate(row, "current_rms"),
                frequency_hz=self._numeric_aggregate(row, "frequency_hz"),
                power_factor=self._numeric_aggregate(row, "power_factor"),
                apparent_power_va=self._numeric_aggregate(row, "apparent_power_va"),
                active_power_w=self._numeric_aggregate(row, "active_power_w"),
                voltage_status_counts=VoltageStatusCounts(
                    adequate=int(row["voltage_adequate_count"]),
                    precarious=int(row["voltage_precarious_count"]),
                    critical=int(row["voltage_critical_count"]),
                ),
                frequency_status_counts=FrequencyStatusCounts(
                    adequate=int(row["frequency_adequate_count"]),
                    out_of_range=int(row["frequency_out_of_range_count"]),
                ),
            )
            for row in rows
        ]

        return MeasurementAggregateResponse(
            device_id=device.device_id,
            interval=interval,
            timezone=timezone_name,
            start_at=start_at,
            end_at=end_at,
            total_buckets=len(items),
            total_samples=sum(item.sample_count for item in items),
            items=items,
        )

    @staticmethod
    def _numeric_aggregate(row: dict[str, object], prefix: str) -> NumericAggregate:
        return NumericAggregate(
            average=float(row[f"{prefix}_average"]),
            minimum=float(row[f"{prefix}_minimum"]),
            maximum=float(row[f"{prefix}_maximum"]),
        )

    async def get_by_id(self, measurement_id: UUID) -> tuple[Measurement, Device]:
        result = await self.measurement_repository.get_by_id_with_device(measurement_id)
        if result is None:
            raise MeasurementNotFoundError
        return result
