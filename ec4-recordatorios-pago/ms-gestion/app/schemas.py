"""Esquemas Pydantic v2 para validación de entrada/salida del MS-Gestión."""
import datetime as dt
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


# ----------------------------- CLIENTES -----------------------------
class ClienteBase(BaseModel):
    nombre: str = Field(..., max_length=100)
    apellido: str = Field(..., max_length=100)
    dni: str = Field(..., max_length=20)
    email: Optional[str] = Field(None, max_length=100)
    telefono: Optional[str] = Field(None, max_length=20)
    telegram_chat_id: Optional[int] = None
    estado: str = Field("activo", max_length=20)


class ClienteCreate(ClienteBase):
    pass


class ClienteUpdate(BaseModel):
    nombre: Optional[str] = Field(None, max_length=100)
    apellido: Optional[str] = Field(None, max_length=100)
    dni: Optional[str] = Field(None, max_length=20)
    email: Optional[str] = Field(None, max_length=100)
    telefono: Optional[str] = Field(None, max_length=20)
    telegram_chat_id: Optional[int] = None
    estado: Optional[str] = Field(None, max_length=20)


class ChatIdPayload(BaseModel):
    telegram_chat_id: int


class ClienteOut(ClienteBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    creado_en: Optional[dt.datetime] = None


# ----------------------------- DEUDAS -------------------------------
class DeudaBase(BaseModel):
    cliente_id: int
    monto: Decimal = Field(..., ge=0, decimal_places=2)
    descripcion: Optional[str] = Field(None, max_length=200)
    fecha_vencimiento: dt.date


class DeudaCreate(DeudaBase):
    pass


class DeudaEstadoUpdate(BaseModel):
    estado: str = Field(..., pattern="^(pendiente|vencida|pagada|en_mora)$")


class DeudaOut(DeudaBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    estado: str
    dias_atraso: int
    creado_en: Optional[dt.datetime] = None


class DeudaConClienteOut(DeudaOut):
    cliente: Optional[ClienteOut] = None


# ------------------------------ PAGOS -------------------------------
class PagoBase(BaseModel):
    deuda_id: int
    monto_pagado: Decimal = Field(..., ge=0, decimal_places=2)


class PagoCreate(PagoBase):
    pass


class PagoOut(PagoBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fecha_pago: Optional[dt.datetime] = None


# ------------------------- NOTIFICACIONES ---------------------------
class NotificacionCreate(BaseModel):
    cliente_id: Optional[int] = None
    deuda_id: Optional[int] = None
    tipo: str = Field("recordatorio", max_length=30)
    mensaje: Optional[str] = None
    canal: str = Field("telegram", max_length=20)
    estado: str = Field("enviado", max_length=20)


class NotificacionOut(NotificacionCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fecha: Optional[dt.datetime] = None


# ------------------------------ RESPUESTA ---------------------------
class MessageResponse(BaseModel):
    detail: str
