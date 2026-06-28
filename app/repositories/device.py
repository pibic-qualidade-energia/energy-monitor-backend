from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.device import Device


class DeviceRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_device_id(self, device_id: str) -> Device | None:
        result = await self.db.execute(select(Device).where(Device.device_id == device_id))
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        device_id: str,
        name: str | None,
        nominal_voltage: int,
        api_key_hash: str,
        api_key_prefix: str,
        api_key_created_at: datetime,
    ) -> Device:
        device = Device(
            device_id=device_id,
            name=name,
            nominal_voltage=nominal_voltage,
            api_key_hash=api_key_hash,
            api_key_prefix=api_key_prefix,
            api_key_created_at=api_key_created_at,
        )
        self.db.add(device)
        await self.db.flush()
        return device

    async def update_api_key(
        self,
        device: Device,
        *,
        api_key_hash: str,
        api_key_prefix: str,
        api_key_created_at: datetime,
    ) -> Device:
        device.api_key_hash = api_key_hash
        device.api_key_prefix = api_key_prefix
        device.api_key_created_at = api_key_created_at
        await self.db.flush()
        return device
