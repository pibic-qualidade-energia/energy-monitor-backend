from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.device import DeviceCreate, DeviceResponse
from app.services.device import DeviceService
from app.services.errors import DeviceAlreadyExistsError

router = APIRouter(prefix="/devices", tags=["Devices"])


@router.post(
    "",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_device(
    payload: DeviceCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DeviceResponse:
    service = DeviceService(db)

    try:
        device = await service.create(payload)
    except DeviceAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe um dispositivo com esse device_id.",
        ) from exc

    return DeviceResponse.model_validate(device)
