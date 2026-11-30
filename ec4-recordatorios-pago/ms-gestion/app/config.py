"""Configuración central de MS-Gestión usando pydantic-settings."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Variables de entorno del microservicio de gestión."""

    # Base de datos
    database_url: str = "postgresql://cobranzas:cobranzas123@postgres:5432/cobranzas_db"

    # Redis
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_channel: str = "eventos:cobranzas"

    # Aplicación
    app_name: str = "EC4 - MS Gestión de Cobranzas"
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"

    # Scheduler
    scheduler_interval_minutos: int = 1
    dias_alerta_proximo_vencimiento: int = 3

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache()
def get_settings() -> Settings:
    """Retorna una instancia cacheada de la configuración."""
    return Settings()


settings: Settings = get_settings()
