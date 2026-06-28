from datetime import datetime
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.period import validate_period
from app.core.security import require_admin_api_key, require_device_api_key
from app.db.session import get_db
from app.schemas.measurement import (
    AggregationInterval,
    MeasurementAggregateResponse,
    MeasurementBatchCreate,
    MeasurementBatchResponse,
    MeasurementCreate,
    MeasurementPageResponse,
    MeasurementResponse,
    MeasurementSortOrder,
)
from app.services.errors import (
    DeviceInactiveError,
    DeviceNotFoundError,
    DuplicateMeasurementError,
    InvalidApiKeyError,
    MeasurementNotFoundError,
)
from app.services.measurement import MeasurementService

router = APIRouter(prefix="/measurements", tags=["Measurements"])


@router.post(
    "",
    response_model=MeasurementResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_measurement(
    payload: MeasurementCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    api_key: Annotated[str, Depends(require_device_api_key)],
) -> MeasurementResponse:
    service = MeasurementService(db)

    try:
        measurement, device = await service.create(payload, api_key)
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dispositivo não cadastrado.",
        ) from exc
    except InvalidApiKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API Key inválida para o dispositivo informado.",
            headers={"WWW-Authenticate": "ApiKey"},
        ) from exc
    except DeviceInactiveError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Dispositivo inativo.",
        ) from exc
    except DuplicateMeasurementError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma medição com essa sequência para o dispositivo.",
        ) from exc

    return MeasurementService.to_response(measurement, device)


@router.post(
    "/batch",
    response_model=MeasurementBatchResponse,
    status_code=status.HTTP_200_OK,
)
async def create_measurement_batch(
    payload: MeasurementBatchCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    api_key: Annotated[str, Depends(require_device_api_key)],
) -> MeasurementBatchResponse:
    service = MeasurementService(db)

    try:
        return await service.create_batch(payload, api_key)
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dispositivo não cadastrado.",
        ) from exc
    except InvalidApiKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API Key inválida para o dispositivo informado.",
            headers={"WWW-Authenticate": "ApiKey"},
        ) from exc
    except DeviceInactiveError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Dispositivo inativo.",
        ) from exc


@router.get(
    "",
    response_model=MeasurementPageResponse,
    dependencies=[Depends(require_admin_api_key)],
)
async def list_measurements(
    db: Annotated[AsyncSession, Depends(get_db)],
    device_id: Annotated[
        str | None,
        Query(
            min_length=3,
            max_length=100,
            description="Identificador externo da placa ESP32.",
        ),
    ] = None,
    start_at: Annotated[
        datetime | None,
        Query(description="Início inclusivo do período em ISO 8601 com fuso horário."),
    ] = None,
    end_at: Annotated[
        datetime | None,
        Query(description="Fim inclusivo do período em ISO 8601 com fuso horário."),
    ] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
    sort_order: Annotated[MeasurementSortOrder, Query()] = MeasurementSortOrder.DESC,
) -> MeasurementPageResponse:
    validate_period(start_at, end_at)

    service = MeasurementService(db)
    rows, total_items = await service.list(
        device_id=device_id,
        start_at=start_at,
        end_at=end_at,
        page=page,
        page_size=page_size,
        sort_order=sort_order,
    )

    total_pages = (total_items + page_size - 1) // page_size if total_items else 0

    return MeasurementPageResponse(
        items=[MeasurementService.to_response(measurement, device) for measurement, device in rows],
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1 and total_pages > 0,
    )


@router.get(
    "/aggregates",
    response_model=MeasurementAggregateResponse,
    dependencies=[Depends(require_admin_api_key)],
)
async def aggregate_measurements(
    db: Annotated[AsyncSession, Depends(get_db)],
    device_id: Annotated[
        str,
        Query(
            min_length=3,
            max_length=100,
            description="Identificador externo da placa ESP32.",
        ),
    ],
    start_at: Annotated[
        datetime,
        Query(description="Início inclusivo do período em ISO 8601 com fuso horário."),
    ],
    end_at: Annotated[
        datetime,
        Query(description="Fim inclusivo do período em ISO 8601 com fuso horário."),
    ],
    interval: Annotated[
        AggregationInterval,
        Query(description="Janela temporal: 10m, 1h ou 1d."),
    ] = AggregationInterval.TEN_MINUTES,
    timezone_name: Annotated[
        str,
        Query(
            alias="timezone",
            min_length=1,
            max_length=100,
            description="Fuso IANA usado para alinhar os intervalos.",
        ),
    ] = "America/Araguaina",
) -> MeasurementAggregateResponse:
    validate_period(start_at, end_at)

    try:
        ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="timezone deve ser um fuso IANA válido, como America/Araguaina.",
        ) from exc

    service = MeasurementService(db)

    try:
        return await service.aggregate(
            device_id=device_id,
            start_at=start_at,
            end_at=end_at,
            interval=interval,
            timezone_name=timezone_name,
        )
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dispositivo não cadastrado.",
        ) from exc


@router.get(
    "/{measurement_id}",
    response_model=MeasurementResponse,
    dependencies=[Depends(require_admin_api_key)],
)
async def get_measurement(
    measurement_id: UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MeasurementResponse:
    service = MeasurementService(db)

    try:
        measurement, device = await service.get_by_id(measurement_id)
    except MeasurementNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medição não encontrada.",
        ) from exc

    return MeasurementService.to_response(measurement, device)
