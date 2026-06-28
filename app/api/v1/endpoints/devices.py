from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import require_admin_api_key
from app.db.session import get_db
from app.schemas.device import DeviceCreate, DeviceCredentialsResponse
from app.services.device import DeviceService
from app.services.errors import DeviceAlreadyExistsError, DeviceNotFoundError

router = APIRouter(prefix="/devices", tags=["Devices"])


@router.post(
    "",
    response_model=DeviceCredentialsResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin_api_key)],
)
async def create_device(
    payload: DeviceCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DeviceCredentialsResponse:
    service = DeviceService(db)

    try:
        device, api_key = await service.create(payload)
    except DeviceAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe um dispositivo com esse device_id.",
        ) from exc

    return DeviceCredentialsResponse.model_validate({**device.__dict__, "api_key": api_key})


@router.post(
    "/{device_id}/rotate-api-key",
    response_model=DeviceCredentialsResponse,
    dependencies=[Depends(require_admin_api_key)],
)
async def rotate_device_api_key(
    device_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DeviceCredentialsResponse:
    service = DeviceService(db)

    try:
        device, api_key = await service.rotate_api_key(device_id)
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dispositivo não cadastrado.",
        ) from exc

    return DeviceCredentialsResponse.model_validate({**device.__dict__, "api_key": api_key})
