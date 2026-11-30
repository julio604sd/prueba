"""Servicio de IA con Google Gemini.

Compatible con API keys formato "AIzaSy..." y "AQ..." (nuevo formato 2025).
Se usa SIEMPRE la API moderna:
    genai.configure(api_key=...)
    model = genai.GenerativeModel("gemini-1.5-flash")
    response = model.generate_content(prompt)
NO se usan métodos como genai.list_models() que fallan con claves nuevas.
"""
import json
import logging
import os
from typing import Any, Dict, List, Optional

import google.generativeai as genai

from .config import settings

logger = logging.getLogger(__name__)

_configurado: bool = False
_modelo: Optional[genai.GenerativeModel] = None


def _asegurar_configuracion() -> Optional[genai.GenerativeModel]:
    """Configura genai y retorna el modelo (lazy, una sola vez)."""
    global _configurado, _modelo
    api_key = os.getenv("GEMINI_API_KEY", settings.gemini_api_key)

    if not api_key:
        logger.warning("[AI] GEMINI_API_KEY no está configurada.")
        return None

    if not _configurado:
        try:
            # genai.configure acepta tanto claves AIzaSy... como AQ...
            genai.configure(api_key=api_key)
            _modelo = genai.GenerativeModel(settings.gemini_model)
            _configurado = True
            logger.info(
                f"[AI] Gemini configurado con modelo {settings.gemini_model}."
            )
        except Exception as exc:
            logger.error(f"[AI] Error al configurar Gemini: {exc}")
            return None
    return _modelo


def _llamar_gemini(prompt: str) -> Optional[str]:
    """Envía el prompt a Gemini y retorna el texto o None si falla."""
    modelo = _asegurar_configuracion()
    if modelo is None:
        return None
    try:
        response = modelo.generate_content(prompt)
        texto = (response.text or "").strip()
        return texto if texto else None
    except Exception as exc:
        logger.error(f"[AI] Error al generar contenido con Gemini: {exc}")
        return None


# ---------------------------------------------------------------------
# Generación de mensajes de cobro / recordatorio
# ---------------------------------------------------------------------
def generar_mensaje_cobro(deuda_data: Dict[str, Any]) -> str:
    """Genera un mensaje de recordatorio de pago personalizado vía Gemini.

    deuda_data: payload del evento (nombre_completo, monto, descripcion,
    fecha_vencimiento, dias_atraso, tipo de evento, etc.)
    """
    nombre = deuda_data.get("nombre_completo", "Estimado cliente")
    descripcion = deuda_data.get("descripcion", "su cuota pendiente")
    monto = deuda_data.get("monto", 0.0)
    fecha_vencimiento = deuda_data.get("fecha_vencimiento", "N/D")
    dias_atraso = int(deuda_data.get("dias_atraso", 0) or 0)
    tipo_evento = deuda_data.get("tipo_evento", "DEUDA_VENCIDA")

    prompt = f"""
Eres un asistente de cobranzas de una empresa financiera peruana.
Genera un MENSAJE DE RECORDATORIO DE PAGO personalizado para
Telegram. Datos del cliente:
- Nombre: {nombre}
- Descripción de deuda: {descripcion}
- Monto: S/. {monto}
- Fecha vencimiento: {fecha_vencimiento}
- Días de atraso: {dias_atraso}
- Tipo: {tipo_evento}

Reglas:
1. Tono amable pero firme, profesional.
2. Si dias_atraso == 0 o tipo es PROXIMA_VENCER: tono preventivo,
   amistoso, sin mencionar mora.
3. Si dias_atraso > 0: tono más serio, mencionar posible recargo.
4. Máximo 400 caracteres.
5. Incluir un emoji apropiado (no más de 2).
6. Cerrar con invitación a responder dudas.
7. NO inventar datos que no están en el prompt.
""".strip()

    mensaje = _llamar_gemini(prompt)
    if mensaje is None:
        # Fallback determinístico si Gemini no responde
        logger.info("[AI] Usando mensaje de respaldo (fallback).")
        if tipo_evento == "DEUDA_PROXIMA_VENCER" or dias_atraso == 0:
            mensaje = (
                f"Hola {nombre} 👋, le recordamos amablemente que su "
                f"'{descripcion}' por S/. {monto} vence el {fecha_vencimiento}. "
                "Puede realizar su pago para evitar recargos. "
                "¿Tiene alguna duda? Respóndanos este mensaje."
            )
        else:
            mensaje = (
                f"Estimado(a) {nombre}, su deuda '{descripcion}' por S/. {monto} "
                f"vence el {fecha_vencimiento} y registra {dias_atraso} día(s) de "
                "atraso, lo cual podría generar recargos según su contrato. "
                "Le invitamos a regularizar su pago. Si ya pagó o tiene dudas, "
                "responda este mensaje. 🙏"
            )
    return mensaje[:800]


# ---------------------------------------------------------------------
# Respuestas a consultas de clientes vía Telegram
# ---------------------------------------------------------------------
def responder_consulta_cliente(
    mensaje_cliente: str, datos_cliente: Dict[str, Any]
) -> str:
    """Responde la consulta de un cliente usando Gemini y sus datos reales."""
    nombre = datos_cliente.get("nombre", "cliente")
    deudas: List[Dict[str, Any]] = datos_cliente.get("deudas", [])

    try:
        lista_deudas_json = json.dumps(deudas, ensure_ascii=False, default=str)
    except Exception:
        lista_deudas_json = str(deudas)

    prompt = f"""
Eres un asistente virtual de cobranzas. El cliente te escribió
por Telegram. Contexto del cliente:
- Nombre: {nombre}
- Deudas activas: {lista_deudas_json}

Mensaje del cliente: "{mensaje_cliente}"

Instrucciones:
1. Responde en español, tono cercano y profesional.
2. Usa SOLO los datos del contexto, NO inventes cifras.
3. Si el cliente pregunta por monto/fecha/vencimiento,
   responde con los datos exactos.
4. Si el cliente dice que ya pagó, agradece y pide el
   comprobante.
5. Si no entiendes, pide aclaración.
6. Máximo 500 caracteres.
""".strip()

    respuesta = _llamar_gemini(prompt)
    if respuesta is None:
        # Fallback sin IA
        logger.info("[AI] Usando respuesta de respaldo (fallback).")
        if deudas:
            lineas = [f"Hola {nombre}, estas son tus deudas registradas:"]
            for d in deudas:
                lineas.append(
                    f"- {d.get('descripcion', 'Deuda')}: S/. {d.get('monto', 0)} "
                    f"(vence {d.get('fecha_vencimiento', 'N/D')}, "
                    f"estado: {d.get('estado', 'pendiente')})"
                )
            lineas.append("¿Necesitas ayuda con algún pago? 🙏")
            respuesta = "\n".join(lineas)
        else:
            respuesta = (
                f"Hola {nombre}, actualmente no registras deudas pendientes. "
                "Si tienes alguna consulta, escríbenos con confianza. 🙂"
            )
    return respuesta[:1000]
