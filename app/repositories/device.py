from datetime import datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.device import Device
from app.schemas.device import DeviceSortOrder


class DeviceRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_device_id(self, device_id: str) -> Device | None:
        result = await self.db.execute(select(Device).where(Device.device_id == device_id))
        return result.scalar_one_or_none()

    async def get_by_id(self, device_db_id: UUID) -> Device | None:
        result = await self.db.execute(select(Device).where(Device.id == device_db_id))
        return result.scalar_one_or_none()

    async def list(
        self,
        *,
        search: str | None,
        is_active: bool | None,
        page: int,
        page_size: int,
        sort_order: DeviceSortOrder,
    ) -> tuple[list[Device], int]:
        filters = []

        if search:
            normalized_search = search.strip()
            if normalized_search:
                escaped_search = (
                    normalized_search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                )
                pattern = f"%{escaped_search}%"
                filters.append(
                    or_(
                        Device.device_id.ilike(pattern, escape="\\"),
                        Device.name.ilike(pattern, escape="\\"),
                    )
                )

        if is_active is not None:
            filters.append(Device.is_active.is_(is_active))

        count_query = select(func.count(Device.id)).where(*filters)
        total_items = int((await self.db.scalar(count_query)) or 0)

        order_expression = (
            Device.created_at.asc()
            if sort_order == DeviceSortOrder.ASC
            else Device.created_at.desc()
        )

        query = (
            select(Device)
            .where(*filters)
            .order_by(order_expression, Device.device_id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self.db.execute(query)
        return list(result.scalars().all()), total_items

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

    async def update(self, device: Device, **changes: object) -> Device:
        for field, value in changes.items():
            setattr(device, field, value)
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
