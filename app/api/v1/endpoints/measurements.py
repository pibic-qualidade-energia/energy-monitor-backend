from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import require_device_api_key
from app.db.session import get_db
from app.schemas.measurement import MeasurementCreate, MeasurementResponse
from app.services.errors import (
    DeviceInactiveError,
    DeviceNotFoundError,
    DuplicateMeasurementError,
    InvalidApiKeyError,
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

    return MeasurementResponse(
        id=measurement.id,
        device_id=device.device_id,
        sequence=measurement.sequence,
        measured_at=measurement.measured_at,
        voltage_rms=float(measurement.voltage_rms),
        current_rms=float(measurement.current_rms),
        frequency_hz=float(measurement.frequency_hz),
        phase_angle_deg=float(measurement.phase_angle_deg),
        power_factor=float(measurement.power_factor),
        apparent_power_va=float(measurement.apparent_power_va),
        active_power_w=float(measurement.active_power_w),
        voltage_status=measurement.voltage_status,
        frequency_status=measurement.frequency_status,
        anomaly_status=measurement.anomaly_status,
        firmware_version=measurement.firmware_version,
        created_at=measurement.created_at,
    )
