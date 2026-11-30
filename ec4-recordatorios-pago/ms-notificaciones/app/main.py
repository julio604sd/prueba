"""Punto de entrada FastAPI del MS-Notificaciones (puerto 8002).

Hilos en segundo plano:
  - Bot de Telegram (polling, threading)
  - Suscriptor Redis Pub/Sub (threading)
El hilo principal corre uvicorn/FastAPI.
"""
import logging

from fastapi import FastAPI
from pydantic import BaseModel

from . import redis_subscriber, telegram_bot
from .config import settings
from .notification_log import obtener_log_local

# ----------------------------- Logging ------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("ms-notificaciones")

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Microservicio de notificaciones: suscriptor Redis, bot de "
        "Telegram y generación de mensajes con Google Gemini."
    ),
)


class EventoTest(BaseModel):
    tipo: str = "DEUDA_VENCIDA"
    data: dict = {}


@app.on_event("startup")
def on_startup() -> None:
    """Levanta el bot de Telegram y el suscriptor de Redis."""
    logger.info("[MS-NOTIF] Iniciando microservicio de notificaciones...")
    try:
        telegram_bot.iniciar_bot()
    except Exception as exc:
        logger.error(f"[MS-NOTIF] Error al iniciar el bot: {exc}")
    try:
        redis_subscriber.iniciar_subscriber()
    except Exception as exc:
        logger.error(f"[MS-NOTIF] Error al iniciar el subscriber: {exc}")
    logger.info("[MS-NOTIF] Listo.")


@app.on_event("shutdown")
def on_shutdown() -> None:
    redis_subscriber.detener_subscriber()
    telegram_bot.detener_bot()
    logger.info("[MS-NOTIF] Apagado.")


@app.get("/", tags=["Salud"])
def raiz() -> dict:
    return {
        "servicio": settings.app_name,
        "version": settings.app_version,
        "estado": "operativo",
    }


@app.get("/health", tags=["Salud"])
def health() -> dict:
    return {"status": "ok"}


@app.post("/test/evento", tags=["Pruebas"], summary="Inyectar evento de prueba")
def inyectar_evento(evento: EventoTest) -> dict:
    """Permite probar el flujo sin esperar al scheduler/Redis."""
    try:
        redis_subscriber.procesar_evento(evento.model_dump())
        return {"detail": "Evento procesado correctamente"}
    except Exception as exc:
        logger.error(f"[MS-NOTIF] Error procesando evento de prueba: {exc}")
        return {"detail": f"Error: {exc}"}


@app.get("/log-local", tags=["Pruebas"])
def log_local() -> list:
    """Buffer local de notificaciones (fallback si MS-Gestión no responde)."""
    return obtener_log_local()
