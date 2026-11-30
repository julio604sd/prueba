"""Endpoints REST para pagos y registro de notificaciones."""
import datetime as dt
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from .. import crud, schemas
from ..database import get_db

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------- PAGOS
pagos_router = APIRouter(prefix="/pagos", tags=["Pagos"])


@pagos_router.post("/", response_model=schemas.PagoOut, status_code=status.HTTP_201_CREATED)
def registrar_pago(pago: schemas.PagoCreate, db: Session = Depends(get_db)):
    """Registra un pago; marca automáticamente la deuda como 'pagada'."""
    deuda = crud.obtener_deuda(db, pago.deuda_id)
    if deuda is None:
        raise HTTPException(status_code=404, detail="Deuda no encontrada")
    return crud.registrar_pago(db, pago)


@pagos_router.get("/", response_model=List[schemas.PagoOut])
def listar_pagos(db: Session = Depends(get_db)):
    """Lista todos los pagos registrados."""
    return crud.listar_pagos(db)


# ------------------------------------------------------- NOTIFICACIONES
notificaciones_router = APIRouter(
    prefix="/notificaciones", tags=["Notificaciones"]
)


@notificaciones_router.post(
    "/", response_model=schemas.NotificacionOut, status_code=status.HTTP_201_CREATED
)
def crear_notificacion(
    body: schemas.NotificacionCreate, db: Session = Depends(get_db)
):
    """Registra una notificación en el historial (llamado por MS-Notificaciones)."""
    logger.info(
        f"[API] Registrando notificación tipo={body.tipo} estado={body.estado}"
    )
    return crud.crear_notificacion(db, body)


@notificaciones_router.get("/", response_model=List[schemas.NotificacionOut])
def listar_notificaciones(
    tipo: Optional[str] = Query(None, description="recordatorio/respuesta_ia/alerta"),
    desde: Optional[dt.date] = Query(None, description="Fecha inicio YYYY-MM-DD"),
    hasta: Optional[dt.date] = Query(None, description="Fecha fin YYYY-MM-DD"),
    db: Session = Depends(get_db),
):
    """Lista el historial de notificaciones con filtros opcionales."""
    d_desde = dt.datetime.combine(desde, dt.time.min) if desde else None
    d_hasta = dt.datetime.combine(hasta, dt.time.max) if hasta else None
    return crud.listar_notificaciones(db, tipo=tipo, desde=d_desde, hasta=d_hasta)
