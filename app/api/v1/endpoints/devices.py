from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import require_admin_api_key
from app.db.session import get_db
from app.schemas.device import (
    DeviceCreate,
    DeviceCredentialsResponse,
    DevicePageResponse,
    DeviceResponse,
    DeviceSortOrder,
    DeviceUpdate,
)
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


@router.get(
    "",
    response_model=DevicePageResponse,
    dependencies=[Depends(require_admin_api_key)],
)
async def list_devices(
    db: Annotated[AsyncSession, Depends(get_db)],
    search: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=150,
            description="Pesquisa parcial por device_id ou nome.",
        ),
    ] = None,
    is_active: Annotated[
        bool | None,
        Query(description="Filtra dispositivos ativos ou inativos."),
    ] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
    sort_order: Annotated[DeviceSortOrder, Query()] = DeviceSortOrder.DESC,
) -> DevicePageResponse:
    service = DeviceService(db)
    devices, total_items = await service.list(
        search=search,
        is_active=is_active,
        page=page,
        page_size=page_size,
        sort_order=sort_order,
    )

    total_pages = (total_items + page_size - 1) // page_size if total_items else 0

    return DevicePageResponse(
        items=[DeviceResponse.model_validate(device) for device in devices],
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1 and total_pages > 0,
    )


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


@router.get(
    "/{device_id}",
    response_model=DeviceResponse,
    dependencies=[Depends(require_admin_api_key)],
)
async def get_device(
    device_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DeviceResponse:
    service = DeviceService(db)

    try:
        device = await service.get(device_id)
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dispositivo não cadastrado.",
        ) from exc

    return DeviceResponse.model_validate(device)


@router.patch(
    "/{device_id}",
    response_model=DeviceResponse,
    dependencies=[Depends(require_admin_api_key)],
)
async def update_device(
    device_id: str,
    payload: DeviceUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DeviceResponse:
    service = DeviceService(db)

    try:
        device = await service.update(device_id, payload)
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dispositivo não cadastrado.",
        ) from exc

    return DeviceResponse.model_validate(device)


@router.delete(
    "/{device_id}",
    response_model=DeviceResponse,
    summary="Desativar dispositivo",
    description=(
        "Realiza uma exclusão lógica. O dispositivo deixa de enviar medições, "
        "mas seu cadastro e histórico permanecem armazenados."
    ),
    dependencies=[Depends(require_admin_api_key)],
)
async def deactivate_device(
    device_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DeviceResponse:
    service = DeviceService(db)

    try:
        device = await service.deactivate(device_id)
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dispositivo não cadastrado.",
        ) from exc

    return DeviceResponse.model_validate(device)
