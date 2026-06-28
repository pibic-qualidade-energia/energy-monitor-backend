from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import ApiKeyService
from app.models.device import Device
from app.repositories.device import DeviceRepository
from app.schemas.device import DeviceCreate, DeviceSortOrder, DeviceUpdate
from app.services.errors import DeviceAlreadyExistsError, DeviceNotFoundError


class DeviceService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repository = DeviceRepository(db)
        self.settings = get_settings()

    async def create(self, payload: DeviceCreate) -> tuple[Device, str]:
        existing = await self.repository.get_by_device_id(payload.device_id)
        if existing is not None:
            raise DeviceAlreadyExistsError

        api_key = ApiKeyService.generate()
        created_at = datetime.now(UTC)

        try:
            device = await self.repository.create(
                device_id=payload.device_id,
                name=payload.name,
                nominal_voltage=payload.nominal_voltage,
                api_key_hash=ApiKeyService.hash(api_key, self.settings.api_key_pepper),
                api_key_prefix=ApiKeyService.visible_prefix(api_key),
                api_key_created_at=created_at,
            )
            await self.db.commit()
            await self.db.refresh(device)
        except IntegrityError as exc:
            await self.db.rollback()
            raise DeviceAlreadyExistsError from exc

        return device, api_key

    async def list(
        self,
        *,
        search: str | None,
        is_active: bool | None,
        page: int,
        page_size: int,
        sort_order: DeviceSortOrder,
    ) -> tuple[list[Device], int]:
        return await self.repository.list(
            search=search,
            is_active=is_active,
            page=page,
            page_size=page_size,
            sort_order=sort_order,
        )

    async def get(self, device_id: str) -> Device:
        device = await self.repository.get_by_device_id(device_id)
        if device is None:
            raise DeviceNotFoundError
        return device

    async def update(self, device_id: str, payload: DeviceUpdate) -> Device:
        device = await self.get(device_id)
        changes = payload.model_dump(exclude_unset=True)

        device = await self.repository.update(device, **changes)
        await self.db.commit()
        await self.db.refresh(device)
        return device

    async def deactivate(self, device_id: str) -> Device:
        device = await self.get(device_id)

        if device.is_active:
            device = await self.repository.update(device, is_active=False)
            await self.db.commit()
            await self.db.refresh(device)

        return device

    async def rotate_api_key(self, device_id: str) -> tuple[Device, str]:
        device = await self.repository.get_by_device_id(device_id)
        if device is None:
            raise DeviceNotFoundError

        api_key = ApiKeyService.generate()
        created_at = datetime.now(UTC)

        device = await self.repository.update_api_key(
            device,
            api_key_hash=ApiKeyService.hash(api_key, self.settings.api_key_pepper),
            api_key_prefix=ApiKeyService.visible_prefix(api_key),
            api_key_created_at=created_at,
        )
        await self.db.commit()
        await self.db.refresh(device)

        return device, api_key
