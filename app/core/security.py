from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.core.config import Settings, get_settings

DEVICE_API_KEY_HEADER = "X-API-Key"
ADMIN_API_KEY_HEADER = "X-Admin-Key"

_device_api_key_scheme = APIKeyHeader(
    name=DEVICE_API_KEY_HEADER,
    scheme_name="DeviceApiKey",
    description="API Key exclusiva da placa ESP32.",
    auto_error=False,
)
_admin_api_key_scheme = APIKeyHeader(
    name=ADMIN_API_KEY_HEADER,
    scheme_name="AdminApiKey",
    description="Chave administrativa usada para gerenciar dispositivos e consultar medições.",
    auto_error=False,
)


class ApiKeyService:
    """Gera e valida chaves de alta entropia sem armazenar o valor original."""

    prefix = "em_"

    @classmethod
    def generate(cls) -> str:
        return f"{cls.prefix}{secrets.token_urlsafe(32)}"

    @staticmethod
    def hash(api_key: str, pepper: str) -> str:
        return hmac.new(
            pepper.encode("utf-8"),
            api_key.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    @classmethod
    def verify(cls, api_key: str, expected_hash: str | None, pepper: str) -> bool:
        if not api_key or not expected_hash:
            return False

        calculated_hash = cls.hash(api_key, pepper)
        return hmac.compare_digest(calculated_hash, expected_hash)

    @staticmethod
    def visible_prefix(api_key: str) -> str:
        return api_key[:12]


async def require_device_api_key(
    api_key: Annotated[str | None, Security(_device_api_key_scheme)],
) -> str:
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API Key do dispositivo não informada.",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    return api_key


async def require_admin_api_key(
    api_key: Annotated[str | None, Security(_admin_api_key_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> str:
    if not api_key or not hmac.compare_digest(api_key, settings.admin_api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chave administrativa inválida ou ausente.",
            headers={"WWW-Authenticate": "ApiKey"},
        )
    return api_key
