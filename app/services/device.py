from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.device import Device
from app.repositories.device import DeviceRepository
from app.schemas.device import DeviceCreate
from app.services.errors import DeviceAlreadyExistsError


class DeviceService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repository = DeviceRepository(db)

    async def create(self, payload: DeviceCreate) -> Device:
        existing = await self.repository.get_by_device_id(payload.device_id)
        if existing is not None:
            raise DeviceAlreadyExistsError

        try:
            device = await self.repository.create(
                device_id=payload.device_id,
                name=payload.name,
                nominal_voltage=payload.nominal_voltage,
            )
            await self.db.commit()
            await self.db.refresh(device)
        except IntegrityError as exc:
            await self.db.rollback()
            raise DeviceAlreadyExistsError from exc

        return device
