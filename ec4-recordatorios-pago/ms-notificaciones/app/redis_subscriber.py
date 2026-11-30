"""Suscriptor Redis: consume eventos de 'eventos:cobranzas'.

Al recibir DEUDA_VENCIDA o DEUDA_PROXIMA_VENCER:
  1. Genera el mensaje con ai_service.generar_mensaje_cobro()
  2. Lo envía por Telegram (telegram_bot.enviar_recordatorio)
  3. Registra el log en MS-Gestión (notification_log.registrar)
Corre en un hilo daemon aparte del servidor FastAPI.
"""
import json
import logging
import threading
from typing import Any, Dict, Optional

import redis

from . import ai_service, notification_log, telegram_bot
from .config import settings

logger = logging.getLogger(__name__)

CANAL = settings.redis_channel
_thread: Optional[threading.Thread] = None
_stop_event = threading.Event()


def procesar_evento(evento: Dict[str, Any]) -> None:
    """Procesa un evento recibido del bus de Redis."""
    tipo = evento.get("tipo", "")
    data: Dict[str, Any] = evento.get("data", {}) or {}

    if tipo not in ("DEUDA_VENCIDA", "DEUDA_PROXIMA_VENCER"):
        logger.info(f"[SUBSCRIBER] Evento ignorado: {tipo}")
        return

    logger.info(
        f"[SUBSCRIBER] Evento {tipo} recibido para cliente_id="
        f"{data.get('cliente_id')} deuda_id={data.get('deuda_id')}"
    )

    # Inyectamos el tipo para que el prompt lo considere
    deuda_data = dict(data)
    deuda_data["tipo_evento"] = tipo

    # 1. Mensaje generado con IA (Gemini)
    mensaje = ai_service.generar_mensaje_cobro(deuda_data)

    # 2. Envío por Telegram
    chat_id = data.get("telegram_chat_id")
    estado = "error"
    if chat_id:
        enviado = telegram_bot.enviar_recordatorio(int(chat_id), mensaje)
        estado = "enviado" if enviado else "error"
    else:
        logger.warning(
            "[SUBSCRIBER] El cliente no tiene telegram_chat_id; "
            "no se puede enviar el recordatorio."
        )

    # 3. Registro del log
    notification_log.registrar(
        cliente_id=data.get("cliente_id"),
        deuda_id=data.get("deuda_id"),
        tipo="recordatorio",
        mensaje=mensaje,
        estado=estado,
    )
    logger.info(f"[SUBSCRIBER] Evento {tipo} procesado (estado={estado}).")


def _escuchar() -> None:
    """Loop de suscripción con reconexión automática."""
    while not _stop_event.is_set():
        try:
            r = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                decode_responses=True,
            )
            pubsub = r.pubsub()
            pubsub.subscribe(CANAL)
            logger.info(
                f"[SUBSCRIBER] Suscrito al canal '{CANAL}' en "
                f"{settings.redis_host}:{settings.redis_port}"
            )
            for message in pubsub.listen():
                if _stop_event.is_set():
                    break
                if message.get("type") != "message":
                    continue
                try:
                    evento = json.loads(message["data"])
                    procesar_evento(evento)
                except Exception as exc:
                    logger.error(
                        f"[SUBSCRIBER] Error procesando mensaje: {exc} "
                        f"| raw={str(message.get('data'))[:200]}"
                    )
        except Exception as exc:
            logger.error(f"[SUBSCRIBER] Conexión Redis perdida: {exc}. Reintento en 5s.")
            _stop_event.wait(5)


def iniciar_subscriber() -> None:
    """Lanza el hilo suscriptor (una sola vez)."""
    global _thread
    if _thread is not None and _thread.is_alive():
        return
    _stop_event.clear()
    _thread = threading.Thread(target=_escuchar, name="redis-subscriber", daemon=True)
    _thread.start()
    logger.info("[SUBSCRIBER] Hilo suscriptor de Redis iniciado.")


def detener_subscriber() -> None:
    """Detiene el hilo suscriptor."""
    _stop_event.set()
    logger.info("[SUBSCRIBER] Solicitud de parada recibida.")
