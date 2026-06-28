from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações carregadas das variáveis de ambiente e do arquivo .env."""

    app_name: str = "Energy Monitor API"
    app_version: str = "0.8.0"
    environment: Literal["development", "test", "production"] = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "postgresql+asyncpg://energy_monitor:energy_monitor@db:5432/energy_monitor"
    log_level: str = "INFO"
    admin_api_key: str = Field(default="dev-admin-key-change-me", min_length=16)
    api_key_pepper: str = Field(
        default="dev-api-key-pepper-change-me-32-chars",
        min_length=32,
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @model_validator(mode="after")
    def reject_development_secrets_in_production(self) -> "Settings":
        if self.environment == "production":
            if self.admin_api_key == "dev-admin-key-change-me":
                raise ValueError("ADMIN_API_KEY deve ser alterada em produção.")
            if self.api_key_pepper == "dev-api-key-pepper-change-me-32-chars":
                raise ValueError("API_KEY_PEPPER deve ser alterada em produção.")
        return self


@lru_cache
def get_settings() -> Settings:
    """Mantém uma única instância das configurações durante a execução."""

    return Settings()
