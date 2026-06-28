from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.period import resolve_period
from app.core.security import require_admin_api_key
from app.db.session import get_db
from app.schemas.dashboard import DashboardSummaryResponse
from app.services.dashboard import DashboardService
from app.services.errors import DeviceNotFoundError

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    dependencies=[Depends(require_admin_api_key)],
)
async def get_dashboard_summary(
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
        datetime | None,
        Query(
            description=(
                "Início inclusivo do período em ISO 8601 com fuso. "
                "Quando omitido, são consideradas as últimas 24 horas."
            )
        ),
    ] = None,
    end_at: Annotated[
        datetime | None,
        Query(
            description=(
                "Fim inclusivo do período em ISO 8601 com fuso. "
                "Quando omitido, utiliza o horário atual."
            )
        ),
    ] = None,
) -> DashboardSummaryResponse:
    resolved_start, resolved_end = resolve_period(start_at, end_at)
    service = DashboardService(db)

    try:
        return await service.get_summary(
            device_id=device_id,
            start_at=resolved_start,
            end_at=resolved_end,
        )
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dispositivo não cadastrado.",
        ) from exc
