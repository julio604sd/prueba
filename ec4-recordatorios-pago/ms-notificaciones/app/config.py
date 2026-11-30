"""Configuración del MS-Notificaciones."""
import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Variables de entorno del microservicio de notificaciones."""

    # API keys (acepta formatos AIzaSy... y AQ...)
    gemini_api_key: str = ""
    telegram_bot_token: str = ""

    # Redis
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_channel: str = "eventos:cobranzas"

    # Endpoint interno de MS-Gestión
    ms_gestion_url: str = "http://ms-gestion:8001"

    # Modelo de Gemini
    gemini_model: str = "gemini-1.5-flash"

    app_name: str = "EC4 - MS Notificaciones Inteligentes"
    app_version: str = "1.0.0"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings: Settings = get_settings()

# Alias para uso directo con os.getenv en módulos que lo requieran
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", settings.gemini_api_key)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", settings.telegram_bot_token)
