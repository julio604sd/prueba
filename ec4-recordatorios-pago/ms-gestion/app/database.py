"""Conexión a PostgreSQL con SQLAlchemy 2.0 (engine, session y base)."""
import logging
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Clase base declarativa de los modelos ORM."""
    pass


engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=300,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Dependency de FastAPI que entrega una sesión de BD por petición."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Crea las tablas si no existen (idempotente con el seed SQL)."""
    try:
        from . import models  # noqa: F401  (registra los modelos en Base)

        Base.metadata.create_all(bind=engine)
        logger.info("[MS-GESTION] Tablas verificadas/creadas correctamente.")
    except Exception as exc:  # pragma: no cover
        logger.error(f"[MS-GESTION] Error al inicializar la base de datos: {exc}")
        raise
