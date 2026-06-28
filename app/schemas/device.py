from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DeviceCreate(BaseModel):
    device_id: str = Field(min_length=3, max_length=100, pattern=r"^[A-Za-z0-9._-]+$")
    name: str | None = Field(default=None, max_length=150)
    nominal_voltage: Literal[220] = 220


class DeviceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    device_id: str
    name: str | None
    nominal_voltage: int
    is_active: bool
    api_key_prefix: str | None
    api_key_created_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DeviceCredentialsResponse(DeviceResponse):
    api_key: str = Field(
        description="Chave exibida apenas nesta resposta. Armazene-a no dispositivo.",
    )
