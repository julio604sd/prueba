"""Scheduler con APScheduler: detecta deudas vencidas/próximas a vencer
y publica eventos en Redis Pub/Sub. Corre cada 1 minuto."""
import datetime as dt
import logging
from typing import List

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from . import models
from .config import settings
from .database import SessionLocal
from .redis_publisher import publicar_evento

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def _construir_payload(deuda: models.Deuda, cliente: models.Cliente) -> dict:
    return {
        "cliente_id": cliente.id,
        "nombre_completo": f"{cliente.nombre} {cliente.apellido}",
        "telegram_chat_id": cliente.telegram_chat_id,
        "deuda_id": deuda.id,
        "monto": float(deuda.monto),
        "descripcion": deuda.descripcion or "",
        "fecha_vencimiento": deuda.fecha_vencimiento.isoformat(),
        "dias_atraso": deuda.dias_atraso,
    }


def revisar_deudas() -> None:
    """Job principal del scheduler (cada 1 minuto).

    - Deudas 'pendiente' con fecha_vencimiento <= hoy + 3 días.
    - Si ya venció: estado='vencida', actualiza dias_atraso y publica DEUDA_VENCIDA.
    - Si falta 1-3 días: publica DEUDA_PROXIMA_VENCER.
    - Anti-duplicados: campo notificada_ultima_fecha (máx. 1 evento/día/deuda).
    """
    db = SessionLocal()
    try:
        hoy: dt.date = dt.date.today()
        limite: dt.date = hoy + dt.timedelta(days=settings.dias_alerta_proximo_vencimiento)

        stmt = select(models.Deuda).where(
            models.Deuda.estado == "pendiente",
            models.Deuda.fecha_vencimiento <= limite,
        )
        deudas: List[models.Deuda] = list(db.scalars(stmt).all())
        logger.info(f"[SCHEDULER] Revisión de deudas: {len(deudas)} candidatas.")

        for deuda in deudas:
            cliente: models.Cliente | None = db.get(
                models.Cliente, deuda.cliente_id
            )
            if cliente is None or cliente.estado != "activo":
                continue

            # Evitar duplicados: solo notificar una vez por día por deuda
            if deuda.notificada_ultima_fecha == hoy:
                continue

            tipo_evento: str | None = None

            if deuda.fecha_vencimiento <= hoy:
                # Deuda vencida hoy o antes
                deuda.dias_atraso = (hoy - deuda.fecha_vencimiento).days
                deuda.estado = "vencida" if deuda.dias_atraso <= 3 else "en_mora"
                tipo_evento = "DEUDA_VENCIDA"
            else:
                # Faltan entre 1 y 3 días para vencer
                tipo_evento = "DEUDA_PROXIMA_VENCER"
                deuda.dias_atraso = 0

            payload = _construir_payload(deuda, cliente)
            publicado = publicar_evento(tipo_evento, payload)

            if publicado:
                deuda.notificada_ultima_fecha = hoy

            db.commit()
            logger.info(
                f"[SCHEDULER] Deuda id={deuda.id} -> evento {tipo_evento} "
                f"(publicado={publicado}, estado={deuda.estado})"
            )
    except Exception as exc:
        logger.error(f"[SCHEDULER] Error en la revisión de deudas: {exc}")
        db.rollback()
    finally:
        db.close()


def iniciar_scheduler() -> BackgroundScheduler:
    """Arranca el scheduler en segundo plano (intervalo de 1 minuto)."""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        return _scheduler

    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(
        revisar_deudas,
        trigger="interval",
        minutes=settings.scheduler_interval_minutos,
        id="revision_deudas",
        next_run_time=dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=5),
        replace_existing=True,
    )
    _scheduler.start()
    logger.info(
        "[SCHEDULER] APScheduler iniciado (cada "
        f"{settings.scheduler_interval_minutos} minuto/s)."
    )
    return _scheduler


def detener_scheduler() -> None:
    """Detiene el scheduler si está corriendo."""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("[SCHEDULER] APScheduler detenido.")
        _scheduler = None
