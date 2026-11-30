"""Bot de Telegram (python-telegram-bot v20+, modo async, polling en thread).

Flujo:
  /start -> pide DNI -> valida contra MS-Gestión (GET /clientes/?dni=)
         -> guarda chat_id (POST /clientes/{id}/telegram-chat-id)
  mensaje libre -> obtiene cliente por chat_id + sus deudas
         -> Gemini responde (ai_service.responder_consulta_cliente)
  enviar_recordatorio(chat_id, msg) -> usado por redis_subscriber
"""
import asyncio
import logging
import os
import threading
from typing import Any, Dict, Optional

import requests
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from . import ai_service, notification_log
from .config import settings

logger = logging.getLogger(__name__)

MS_URL = os.getenv("MS_GESTION_URL", settings.ms_gestion_url)
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", settings.telegram_bot_token)

# Referencia a la aplicación para poder enviar mensajes desde otros hilos
_application: Optional[Application] = None
_bot_thread: Optional[threading.Thread] = None
_loop: Optional[asyncio.AbstractEventLoop] = None


# ------------------------- Helpers HTTP -----------------------------
def _get_cliente_por_dni(dni: str) -> Optional[Dict[str, Any]]:
    try:
        r = requests.get(f"{MS_URL}/api/v1/clientes/", params={"dni": dni}, timeout=5)
        if r.status_code == 200:
            datos = r.json()
            return datos[0] if datos else None
    except Exception as exc:
        logger.error(f"[BOT] Error consultando cliente por DNI: {exc}")
    return None


def _get_cliente_por_chat_id(chat_id: int) -> Optional[Dict[str, Any]]:
    try:
        r = requests.get(f"{MS_URL}/api/v1/clientes/", timeout=5)
        if r.status_code == 200:
            for c in r.json():
                if c.get("telegram_chat_id") == chat_id:
                    return c
    except Exception as exc:
        logger.error(f"[BOT] Error listando clientes: {exc}")
    return None


def _guardar_chat_id(cliente_id: int, chat_id: int) -> bool:
    try:
        r = requests.post(
            f"{MS_URL}/api/v1/clientes/{cliente_id}/telegram-chat-id",
            json={"telegram_chat_id": chat_id},
            timeout=5,
        )
        return r.status_code == 200
    except Exception as exc:
        logger.error(f"[BOT] Error guardando chat_id: {exc}")
        return False


def _get_deudas_cliente(cliente_id: int) -> list:
    try:
        r = requests.get(
            f"{MS_URL}/api/v1/deudas/cliente/{cliente_id}", timeout=5
        )
        if r.status_code == 200:
            return r.json()
    except Exception as exc:
        logger.error(f"[BOT] Error consultando deudas: {exc}")
    return []


# --------------------------- Handlers -------------------------------
async def handler_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Comando /start: solicita el DNI para vincular la cuenta."""
    chat_id = update.effective_chat.id
    await update.message.reply_text(
        "👋 ¡Bienvenido al asistente de cobranzas!\n\n"
        "Para vincular tu cuenta, escribe tu número de DNI "
        "(ejemplo: 70012345)."
    )
    # Marcamos que el siguiente mensaje debe interpretarse como DNI
    context.user_data["esperando_dni"] = True


async def handler_mensaje(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Maneja texto libre: vinculación por DNI o consulta con IA."""
    chat_id = update.effective_chat.id
    texto = (update.message.text or "").strip()

    # ---- Paso de vinculación: esperando DNI ----
    if context.user_data.get("esperando_dni"):
        cliente = _get_cliente_por_dni(texto)
        if cliente is None:
            await update.message.reply_text(
                f"❌ No encontramos ningún cliente con DNI '{texto}'.\n"
                "Verifica e intenta nuevamente."
            )
            return
        if not _guardar_chat_id(cliente["id"], chat_id):
            await update.message.reply_text(
                "⚠️ No pude vincular tu cuenta en este momento. "
                "Intenta más tarde."
            )
            return
        context.user_data["esperando_dni"] = False
        context.user_data["cliente_id"] = cliente["id"]
        await update.message.reply_text(
            f"Hola {cliente['nombre']}, ya puedes consultar tus deudas. "
            "Escribe 'estado' para ver tus deudas."
        )
        notification_log.registrar(
            cliente_id=cliente["id"],
            deuda_id=None,
            tipo="alerta",
            mensaje=f"Cuenta vinculada por Telegram (chat_id={chat_id}).",
            estado="enviado",
        )
        return

    # ---- Consulta normal con IA ----
    cliente = _get_cliente_por_chat_id(chat_id)
    if cliente is None:
        await update.message.reply_text(
            "No tienes una cuenta vinculada. Escribe /start para comenzar. 🙂"
        )
        return

    await update.message.reply_text("⏳ Consultando tu información...")

    deudas = _get_deudas_cliente(cliente["id"])
    datos_cliente = {
        "nombre": f"{cliente['nombre']} {cliente['apellido']}",
        "deudas": deudas,
    }

    respuesta = await asyncio.to_thread(
        ai_service.responder_consulta_cliente, texto, datos_cliente
    )

    await update.message.reply_text(respuesta)

    notification_log.registrar(
        cliente_id=cliente["id"],
        deuda_id=None,
        tipo="respuesta_ia",
        mensaje=f"Cliente: {texto[:100]} | Bot: {respuesta[:400]}",
        estado="enviado",
    )


async def handler_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🤖 Comandos disponibles:\n"
        "/start - Vincular tu cuenta con tu DNI\n"
        "/estado - Ver tus deudas\n"
        "Cualquier otro mensaje - Consulta al asistente IA"
    )


async def handler_estado(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Muestra las deudas del cliente sin pasar por la IA."""
    chat_id = update.effective_chat.id
    cliente = _get_cliente_por_chat_id(chat_id)
    if cliente is None:
        await update.message.reply_text(
            "No tienes una cuenta vinculada. Escribe /start primero."
        )
        return

    deudas = _get_deudas_cliente(cliente["id"])
    if not deudas:
        await update.message.reply_text(
            f"Hola {cliente['nombre']}, no registras deudas. ✅"
        )
        return

    lineas = [f"📋 Tus deudas, {cliente['nombre']}:"]
    for d in deudas:
        lineas.append(
            f"• {d.get('descripcion', 'Deuda')} — S/. {d.get('monto')} "
            f"(vence {d.get('fecha_vencimiento')}) [{d.get('estado')}]"
        )
    await update.message.reply_text("\n".join(lineas))


# --------------------- Envío activo de recordatorios ----------------
def enviar_recordatorio(chat_id: int, mensaje: str) -> bool:
    """Envía un mensaje proactivo por Telegram. Invocado por el subscriber."""
    if _application is None or _loop is None:
        logger.error("[BOT] El bot aún no está inicializado.")
        return False
    try:
        future = asyncio.run_coroutine_threadsafe(
            _application.bot.send_message(chat_id=chat_id, text=mensaje),
            _loop,
        )
        future.result(timeout=15)
        logger.info(f"[BOT] Recordatorio enviado a chat_id={chat_id}.")
        return True
    except Exception as exc:
        logger.error(f"[BOT] Error enviando recordatorio: {exc}")
        return False


# ----------------------- Ciclo de vida del bot ----------------------
def _run_polling() -> None:
    """Ejecuta el polling del bot en su propio hilo y event loop."""
    global _application, _loop
    try:
        application = (
            Application.builder().token(TOKEN).build()
        )
        application.add_handler(CommandHandler("start", handler_start))
        application.add_handler(CommandHandler("help", handler_help))
        application.add_handler(CommandHandler("estado", handler_estado))
        application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, handler_mensaje)
        )

        _application = application

        async def _main() -> None:
            await application.initialize()
            await application.start()
            logger.info("[BOT] Bot de Telegram iniciado en modo polling.")
            await application.updater.start_polling(drop_pending_updates=True)
            # Mantener vivo hasta shutdown
            while True:
                await asyncio.sleep(3600)

        loop = asyncio.new_event_loop()
        _loop = loop
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_main())
    except Exception as exc:
        logger.error(f"[BOT] El bot terminó con error: {exc}")


def iniciar_bot() -> bool:
    """Arranca el bot en un hilo aparte si hay token configurado."""
    global _bot_thread
    if not TOKEN or TOKEN == "tu_token_telegram_aqui":
        logger.warning(
            "[BOT] TELEGRAM_BOT_TOKEN no configurado; el bot NO iniciará."
        )
        return False
    if _bot_thread is not None and _bot_thread.is_alive():
        return True
    _bot_thread = threading.Thread(
        target=_run_polling, name="telegram-bot-polling", daemon=True
    )
    _bot_thread.start()
    logger.info("[BOT] Hilo del bot de Telegram lanzado.")
    return True


def detener_bot() -> None:
    """Marca el apagado; el hilo daemon muere con el proceso."""
    global _application
    if _application is not None and _loop is not None:
        try:
            asyncio.run_coroutine_threadsafe(
                _application.stop(), _loop
            ).result(timeout=5)
        except Exception as exc:
            logger.warning(f"[BOT] Aviso al detener: {exc}")
        _application = None
