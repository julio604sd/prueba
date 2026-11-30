"""Modelos ORM (SQLAlchemy 2.0) del MS-Gestión."""
import datetime as dt
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Cliente(Base):
    """Tabla clientes."""

    __tablename__ = "clientes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    apellido: Mapped[str] = mapped_column(String(100), nullable=False)
    dni: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    telefono: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    telegram_chat_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, nullable=True
    )
    estado: Mapped[str] = mapped_column(String(20), default="activo")
    creado_en: Mapped[dt.datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    deudas: Mapped[List["Deuda"]] = relationship(
        back_populates="cliente", cascade="all, delete-orphan"
    )
    notificaciones: Mapped[List["NotificacionLog"]] = relationship(
        back_populates="cliente"
    )

    @property
    def nombre_completo(self) -> str:
        return f"{self.nombre} {self.apellido}"


class Deuda(Base):
    """Tabla deudas."""

    __tablename__ = "deudas"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id"), nullable=False)
    monto: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    descripcion: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    fecha_vencimiento: Mapped[dt.date] = mapped_column(Date, nullable=False)
    estado: Mapped[str] = mapped_column(String(20), default="pendiente")
    dias_atraso: Mapped[int] = mapped_column(default=0)
    # Control anti-duplicados del scheduler: última fecha en que se notificó
    notificada_ultima_fecha: Mapped[Optional[dt.date]] = mapped_column(
        Date, nullable=True
    )
    creado_en: Mapped[dt.datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    cliente: Mapped["Cliente"] = relationship(back_populates="deudas")
    pagos: Mapped[List["Pago"]] = relationship(
        back_populates="deuda", cascade="all, delete-orphan"
    )


class Pago(Base):
    """Tabla pagos."""

    __tablename__ = "pagos"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    deuda_id: Mapped[int] = mapped_column(ForeignKey("deudas.id"), nullable=False)
    monto_pagado: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2), nullable=True
    )
    fecha_pago: Mapped[dt.datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    deuda: Mapped["Deuda"] = relationship(back_populates="pagos")


class NotificacionLog(Base):
    """Tabla notificaciones_log (historial de mensajes enviados)."""

    __tablename__ = "notificaciones_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    cliente_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("clientes.id"), nullable=True
    )
    deuda_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("deudas.id"), nullable=True
    )
    tipo: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    mensaje: Mapped[Optional[str]] = mapped_column(nullable=True)
    canal: Mapped[str] = mapped_column(String(20), default="telegram")
    estado: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    fecha: Mapped[dt.datetime] = mapped_column(DateTime, server_default=func.now())

    cliente: Mapped[Optional["Cliente"]] = relationship(back_populates="notificaciones")
