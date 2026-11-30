"""Endpoints REST para la gestión de deudas."""
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from .. import crud, models, schemas
from ..database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/deudas", tags=["Deudas"])


@router.post("/", response_model=schemas.DeudaOut, status_code=status.HTTP_201_CREATED)
def crear_deuda(deuda: schemas.DeudaCreate, db: Session = Depends(get_db)):
    """Crea una nueva deuda para un cliente existente."""
    cliente = crud.obtener_cliente(db, deuda.cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return crud.crear_deuda(db, deuda)


@router.get("/", response_model=List[schemas.DeudaOut])
def listar_deudas(
    estado: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Lista todas las deudas (filtro opcional ?estado=)."""
    return crud.listar_deudas(db, estado=estado)


@router.get("/vencidas", response_model=List[schemas.DeudaOut])
def listar_deudas_vencidas(db: Session = Depends(get_db)):
    """Lista las deudas vencidas (fecha_vencimiento <= hoy, no pagadas)."""
    return crud.listar_deudas_vencidas(db)


@router.get("/cliente/{cliente_id}", response_model=List[schemas.DeudaOut])
def listar_deudas_cliente(cliente_id: int, db: Session = Depends(get_db)):
    """Lista todas las deudas de un cliente específico."""
    cliente = crud.obtener_cliente(db, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return crud.listar_deudas_por_cliente(db, cliente_id)


@router.put("/{deuda_id}/estado", response_model=schemas.DeudaOut)
def actualizar_estado(
    deuda_id: int,
    body: schemas.DeudaEstadoUpdate,
    db: Session = Depends(get_db),
):
    """Cambia el estado de una deuda (pendiente/vencida/pagada/en_mora)."""
    deuda = crud.obtener_deuda(db, deuda_id)
    if deuda is None:
        raise HTTPException(status_code=404, detail="Deuda no encontrada")
    logger.info(f"[API] Deuda {deuda_id} -> estado {body.estado}")
    return crud.cambiar_estado_deuda(db, deuda, body.estado)
