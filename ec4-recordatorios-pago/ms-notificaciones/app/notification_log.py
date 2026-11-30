"""Registro de notificaciones.

Intenta guardar el log en MS-Gestión vía HTTP POST /api/v1/notificaciones/.
Si falla, lo guarda en memoria (buffer local) para no perder trazabilidad.
"""
import logging
import threading
from typing import Any, Dict, List

import requests

from .config import settings

logger = logging.getLogger(__name__)

# Buffer en memoria como respaldo
_lock = threading.Lock()
_log_local: List[Dict[str, Any]] = []


def registrar(
    cliente_id: int | None,
    deuda_id: int | None,
    tipo: str,
    mensaje: str,
    estado: str = "enviado",
    canal: str = "telegram",
) -> bool:
    """Registra la notificación. Retorna True si se guardó en MS-Gestión."""
    payload = {
        "cliente_id": cliente_id,
        "deuda_id": deuda_id,
        "tipo": tipo,
        "mensaje": mensaje,
        "canal": canal,
        "estado": estado,
    }
    try:
        url = f"{settings.ms_gestion_url}/api/v1/notificaciones/"
        r = requests.post(url, json=payload, timeout=5)
        if r.status_code in (200, 201):
            logger.info(f"[LOG] Notificación registrada en BD (tipo={tipo}).")
            return True
        logger.warning(
            f"[LOG] MS-Gestión respondió {r.status_code}: {r.text[:200]}"
        )
    except Exception as exc:
        logger.error(f"[LOG] Error al registrar notificación en MS-Gestión: {exc}")

    # Fallback: guardar en memoria
    with _lock:
        _log_local.append(payload)
    logger.info("[LOG] Notificación guardada en buffer local (fallback).")
    return False


def obtener_log_local() -> List[Dict[str, Any]]:
    """Retorna copia del buffer en memoria (para depuración/endpoints)."""
    with _lock:
        return list(_log_local)
