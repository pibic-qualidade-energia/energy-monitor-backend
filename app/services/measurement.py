from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import ApiKeyService
from app.models.device import Device
from app.models.measurement import Measurement
from app.repositories.device import DeviceRepository
from app.repositories.measurement import MeasurementRepository
from app.schemas.measurement import AnomalyStatus, MeasurementCreate
from app.services.electrical_metrics import ElectricalMetricsService
from app.services.errors import (
    DeviceInactiveError,
    DeviceNotFoundError,
    DuplicateMeasurementError,
    InvalidApiKeyError,
)


class MeasurementService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.device_repository = DeviceRepository(db)
        self.measurement_repository = MeasurementRepository(db)
        self.settings = get_settings()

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
