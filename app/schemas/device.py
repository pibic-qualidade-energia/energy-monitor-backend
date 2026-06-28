from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DeviceSortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


class DeviceCreate(BaseModel):
    device_id: str = Field(min_length=3, max_length=100, pattern=r"^[A-Za-z0-9._-]+$")
    name: str | None = Field(default=None, max_length=150)
    nominal_voltage: Literal[220] = 220


class DeviceUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=150)
    nominal_voltage: Literal[220] | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "DeviceUpdate":
        if not self.model_fields_set:
            raise ValueError("Informe ao menos um campo para atualização.")
        return self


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


class DevicePageResponse(BaseModel):
    items: list[DeviceResponse]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_next: bool
    has_previous: bool
