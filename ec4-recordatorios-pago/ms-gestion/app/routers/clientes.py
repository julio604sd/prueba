"""Endpoints REST para la gestión de clientes."""
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from .. import crud, models, schemas
from ..database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/clientes", tags=["Clientes"])


@router.post("/", response_model=schemas.ClienteOut, status_code=status.HTTP_201_CREATED)
def crear_cliente(cliente: schemas.ClienteCreate, db: Session = Depends(get_db)):
    """Crea un nuevo cliente."""
    existentes = crud.listar_clientes(db, dni=cliente.dni)
    if existentes:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Ya existe un cliente con DNI {cliente.dni}",
        )
    return crud.crear_cliente(db, cliente)


@router.get("/", response_model=List[schemas.ClienteOut])
def listar_clientes(
    dni: Optional[str] = Query(None, description="Filtrar por DNI exacto"),
    db: Session = Depends(get_db),
):
    """Lista todos los clientes. Permite filtrar por DNI (?dni=...)."""
    return crud.listar_clientes(db, dni=dni)


@router.get("/{cliente_id}", response_model=schemas.ClienteOut)
def obtener_cliente(cliente_id: int, db: Session = Depends(get_db)):
    """Obtiene un cliente por su id."""
    cliente = crud.obtener_cliente(db, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return cliente


@router.put("/{cliente_id}", response_model=schemas.ClienteOut)
def actualizar_cliente(
    cliente_id: int,
    datos: schemas.ClienteUpdate,
    db: Session = Depends(get_db),
):
    """Actualiza los datos de un cliente."""
    cliente = crud.obtener_cliente(db, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return crud.actualizar_cliente(db, cliente, datos)


@router.delete("/{cliente_id}", response_model=schemas.MessageResponse)
def eliminar_cliente(cliente_id: int, db: Session = Depends(get_db)):
    """Elimina un cliente (y sus deudas en cascada)."""
    cliente = crud.obtener_cliente(db, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    crud.eliminar_cliente(db, cliente)
    return {"detail": f"Cliente {cliente_id} eliminado correctamente"}


@router.post(
    "/{cliente_id}/telegram-chat-id",
    response_model=schemas.ClienteOut,
)
def asignar_telegram_chat_id(
    cliente_id: int,
    body: schemas.ChatIdPayload,
    db: Session = Depends(get_db),
):
    """Guarda el telegram_chat_id del cliente (usado por el bot de Telegram)."""
    cliente = crud.obtener_cliente(db, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    logger.info(
        f"[API] Asignando chat_id={body.telegram_chat_id} al cliente {cliente_id}"
    )
    return crud.guardar_chat_id(db, cliente, body.telegram_chat_id)
