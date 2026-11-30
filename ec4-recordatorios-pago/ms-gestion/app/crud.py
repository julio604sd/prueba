"""Operaciones CRUD sobre la base de datos (capa de acceso a datos)."""
import datetime as dt
import logging
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models, schemas

logger = logging.getLogger(__name__)


# ----------------------------- CLIENTES -----------------------------
def crear_cliente(db: Session, data: schemas.ClienteCreate) -> models.Cliente:
    cliente = models.Cliente(**data.model_dump())
    db.add(cliente)
    db.commit()
    db.refresh(cliente)
    logger.info(f"[CRUD] Cliente creado: id={cliente.id} dni={cliente.dni}")
    return cliente


def listar_clientes(db: Session, dni: Optional[str] = None) -> List[models.Cliente]:
    stmt = select(models.Cliente).order_by(models.Cliente.id)
    if dni:
        stmt = stmt.where(models.Cliente.dni == dni)
    return list(db.scalars(stmt).all())


def obtener_cliente(db: Session, cliente_id: int) -> Optional[models.Cliente]:
    return db.get(models.Cliente, cliente_id)


def obtener_cliente_por_chat_id(
    db: Session, chat_id: int
) -> Optional[models.Cliente]:
    stmt = select(models.Cliente).where(models.Cliente.telegram_chat_id == chat_id)
    return db.scalars(stmt).first()


def actualizar_cliente(
    db: Session, cliente: models.Cliente, data: schemas.ClienteUpdate
) -> models.Cliente:
    for campo, valor in data.model_dump(exclude_unset=True).items():
        setattr(cliente, campo, valor)
    db.commit()
    db.refresh(cliente)
    logger.info(f"[CRUD] Cliente actualizado: id={cliente.id}")
    return cliente


def eliminar_cliente(db: Session, cliente: models.Cliente) -> None:
    db.delete(cliente)
    db.commit()
    logger.info(f"[CRUD] Cliente eliminado: id={cliente.id}")


def guardar_chat_id(
    db: Session, cliente: models.Cliente, chat_id: int
) -> models.Cliente:
    cliente.telegram_chat_id = chat_id
    db.commit()
    db.refresh(cliente)
    logger.info(
        f"[CRUD] telegram_chat_id={chat_id} guardado para cliente id={cliente.id}"
    )
    return cliente


# ------------------------------ DEUDAS ------------------------------
def crear_deuda(db: Session, data: schemas.DeudaCreate) -> models.Deuda:
    deuda = models.Deuda(**data.model_dump())
    # Cálculo inicial de días de atraso
    hoy = dt.date.today()
    if deuda.fecha_vencimiento < hoy:
        deuda.dias_atraso = (hoy - deuda.fecha_vencimiento).days
        deuda.estado = "vencida" if deuda.dias_atraso <= 3 else "en_mora"
    db.add(deuda)
    db.commit()
    db.refresh(deuda)
    logger.info(f"[CRUD] Deuda creada: id={deuda.id} cliente={deuda.cliente_id}")
    return deuda


def listar_deudas(
    db: Session, estado: Optional[str] = None
) -> List[models.Deuda]:
    stmt = select(models.Deuda).order_by(models.Deuda.id)
    if estado:
        stmt = stmt.where(models.Deuda.estado == estado)
    return list(db.scalars(stmt).all())


def listar_deudas_vencidas(db: Session) -> List[models.Deuda]:
    hoy = dt.date.today()
    stmt = select(models.Deuda).where(
        models.Deuda.fecha_vencimiento <= hoy,
        models.Deuda.estado.in_(["pendiente", "vencida", "en_mora"]),
    )
    return list(db.scalars(stmt).all())


def listar_deudas_por_cliente(db: Session, cliente_id: int) -> List[models.Deuda]:
    stmt = (
        select(models.Deuda)
        .where(models.Deuda.cliente_id == cliente_id)
        .order_by(models.Deuda.fecha_vencimiento)
    )
    return list(db.scalars(stmt).all())


def obtener_deuda(db: Session, deuda_id: int) -> Optional[models.Deuda]:
    return db.get(models.Deuda, deuda_id)


def cambiar_estado_deuda(
    db: Session, deuda: models.Deuda, nuevo_estado: str
) -> models.Deuda:
    deuda.estado = nuevo_estado
    if nuevo_estado == "pagada":
        deuda.dias_atraso = 0
    db.commit()
    db.refresh(deuda)
    logger.info(f"[CRUD] Deuda id={deuda.id} -> estado={nuevo_estado}")
    return deuda


# ------------------------------ PAGOS -------------------------------
def registrar_pago(db: Session, data: schemas.PagoCreate) -> models.Pago:
    pago = models.Pago(**data.model_dump())
    db.add(pago)
    # Marcar la deuda como pagada
    deuda = db.get(models.Deuda, data.deuda_id)
    if deuda is not None:
        deuda.estado = "pagada"
        deuda.dias_atraso = 0
    db.commit()
    db.refresh(pago)
    logger.info(f"[CRUD] Pago registrado: id={pago.id} deuda={pago.deuda_id}")
    return pago


def listar_pagos(db: Session) -> List[models.Pago]:
    stmt = select(models.Pago).order_by(models.Pago.fecha_pago.desc())
    return list(db.scalars(stmt).all())


# -------------------------- NOTIFICACIONES --------------------------
def crear_notificacion(
    db: Session, data: schemas.NotificacionCreate
) -> models.NotificacionLog:
    log = models.NotificacionLog(**data.model_dump())
    db.add(log)
    db.commit()
    db.refresh(log)
    logger.info(
        f"[CRUD] Notificación registrada: id={log.id} tipo={log.tipo} estado={log.estado}"
    )
    return log


def listar_notificaciones(
    db: Session,
    tipo: Optional[str] = None,
    desde: Optional[dt.datetime] = None,
    hasta: Optional[dt.datetime] = None,
) -> List[models.NotificacionLog]:
    stmt = select(models.NotificacionLog).order_by(
        models.NotificacionLog.fecha.desc()
    )
    if tipo:
        stmt = stmt.where(models.NotificacionLog.tipo == tipo)
    if desde:
        stmt = stmt.where(models.NotificacionLog.fecha >= desde)
    if hasta:
        stmt = stmt.where(models.NotificacionLog.fecha <= hasta)
    return list(db.scalars(stmt).all())
