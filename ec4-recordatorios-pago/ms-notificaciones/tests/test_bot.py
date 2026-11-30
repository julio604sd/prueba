"""Tests del MS-Notificaciones.

Ejecutar: pytest tests/test_bot.py
Verifican la lógica de procesamiento de eventos y fallbacks de IA
sin requerir conexión real a Telegram/Gemini/Redis.
"""
import os
import sys

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
)


def test_generar_mensaje_cobro_fallback():
    """Sin API key válida debe retornar un mensaje de respaldo no vacío."""
    from app import ai_service

    deuda = {
        "nombre_completo": "Juan Pérez",
        "descripcion": "Cuota 3 crédito vehicular",
        "monto": 500.0,
        "fecha_vencimiento": "2026-11-28",
        "dias_atraso": 2,
        "tipo_evento": "DEUDA_VENCIDA",
    }
    msg = ai_service.generar_mensaje_cobro(deuda)
    assert isinstance(msg, str) and len(msg) > 20
    assert "Juan Pérez" in msg or "S/. 500" in msg


def test_responder_consulta_cliente_fallback():
    from app import ai_service

    datos = {
        "nombre": "María López",
        "deudas": [
            {
                "descripcion": "Cuota 7 préstamo personal",
                "monto": 800.0,
                "fecha_vencimiento": "2026-12-01",
                "estado": "pendiente",
            }
        ],
    }
    r = ai_service.responder_consulta_cliente("¿cuánto debo?", datos)
    assert isinstance(r, str) and len(r) > 10


def test_procesar_evento_ignora_tipo_desconocido(caplog=None):
    """Un evento de tipo desconocido no debe lanzar excepción."""
    from app import redis_subscriber

    redis_subscriber.procesar_evento({"tipo": "OTRO", "data": {}})


def test_enviar_recordatorio_sin_bot():
    """Sin bot inicializado, enviar_recordatorio retorna False (no lanza)."""
    from app import telegram_bot

    assert telegram_bot.enviar_recordatorio(123, "hola") is False
