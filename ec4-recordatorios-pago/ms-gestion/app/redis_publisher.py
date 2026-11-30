"""Publicador de eventos hacia Redis Pub/Sub desde MS-Gestión."""
import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional

import redis

from .config import settings

logger = logging.getLogger(__name__)

_canal_activo: str = settings.redis_channel
_redis_client: Optional[redis.Redis] = None


def _obtener_cliente_redis() -> Optional[redis.Redis]:
    """Crea/reutiliza el cliente Redis. Retorna None si no hay conexión."""
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    try:
        _redis_client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            decode_responses=True,
            socket_connect_timeout=5,
            health_check_interval=30,
        )
        # Ping de validación (no falla en cluster, solo en standalone)
        _redis_client.ping()
        logger.info(
            f"[REDIS] Conectado a {settings.redis_host}:{settings.redis_port}"
        )
        return _redis_client
    except Exception as exc:
        logger.warning(f"[REDIS] No se pudo conectar a Redis: {exc}")
        _redis_client = None
        return None


def cambiar_canal(nuevo_canal: str) -> None:
    """Permite cambiar el canal activo (útil para pruebas)."""
    global _canal_activo
    _canal_activo = nuevo_canal


def construir_evento(tipo_evento: str, payload_data: Dict[str, Any]) -> Dict[str, Any]:
    """Construye la estructura estándar del evento."""
    return {
        "tipo": tipo_evento,
        "timestamp": datetime.utcnow().isoformat(timespec="seconds"),
        "data": payload_data,
    }


def publicar_evento(tipo_evento: str, payload: Dict[str, Any]) -> bool:
    """
    Publica un evento en el canal 'eventos:cobranzas' de Redis.
    Retorna True si se publicó correctamente, False en caso contrario.
    """
    r = _obtener_cliente_redis()
    if r is None:
        logger.error("[REDIS] Cliente no disponible; evento NO publicado.")
        return False

    evento = construir_evento(tipo_evento, payload)
    try:
        mensaje = json.dumps(evento, ensure_ascii=False, default=str)
        r.publish(_canal_activo, mensaje)
        logger.info(
            f"[REDIS] Evento '{tipo_evento}' publicado en canal '{_canal_activo}'"
        )
        return True
    except Exception as exc:
        logger.error(f"[REDIS] Error al publicar evento: {exc}")
        # Invalidamos el cliente para forzar reconexión en el próximo intento
        global _redis_client
        _redis_client = None
        return False
