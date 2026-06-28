from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.measurement import Measurement


class MeasurementRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_device_and_sequence(
        self,
        *,
        device_id: UUID,
        sequence: int,
    ) -> Measurement | None:
        result = await self.db.execute(
            select(Measurement).where(
                Measurement.device_id == device_id,
                Measurement.sequence == sequence,
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        device_id: UUID,
        sequence: int,
        measured_at: datetime,
        voltage_rms: Decimal,
        current_rms: Decimal,
        frequency_hz: Decimal,
        phase_angle_deg: Decimal,
        power_factor: Decimal,
        apparent_power_va: Decimal,
        active_power_w: Decimal,
        voltage_status: str,
        frequency_status: str,
        anomaly_status: str,
        firmware_version: str | None,
    ) -> Measurement:
        measurement = Measurement(
            device_id=device_id,
            sequence=sequence,
            measured_at=measured_at,
            voltage_rms=voltage_rms,
            current_rms=current_rms,
            frequency_hz=frequency_hz,
            phase_angle_deg=phase_angle_deg,
            power_factor=power_factor,
            apparent_power_va=apparent_power_va,
            active_power_w=active_power_w,
            voltage_status=voltage_status,
            frequency_status=frequency_status,
            anomaly_status=anomaly_status,
            firmware_version=firmware_version,
        )
        self.db.add(measurement)
        await self.db.flush()
        return measurement
