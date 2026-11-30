"""Punto de entrada FastAPI del MS-Gestión (puerto 8001)."""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import init_db
from .routers import clientes, deudas, pagos
from .scheduler import detener_scheduler, iniciar_scheduler

# ----------------------------- Logging ------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("ms-gestion")

# -------------------------------- App -------------------------------
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Microservicio de gestión de clientes, deudas y pagos. "
        "Publica eventos DEUDA_VENCIDA / DEUDA_PROXIMA_VENCER en Redis."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers con prefijo /api/v1
app.include_router(clientes.router, prefix=settings.api_prefix)
app.include_router(deudas.router, prefix=settings.api_prefix)
app.include_router(pagos.pagos_router, prefix=settings.api_prefix)
app.include_router(pagos.notificaciones_router, prefix=settings.api_prefix)


@app.on_event("startup")
def on_startup() -> None:
    """Inicializa BD y arranca el scheduler de recordatorios."""
    logger.info("[MS-GESTION] Iniciando microservicio de gestión...")
    try:
        init_db()
    except Exception as exc:
        logger.error(f"[MS-GESTION] No se pudo inicializar la BD: {exc}")
    iniciar_scheduler()
    logger.info("[MS-GESTION] Listo. Swagger en /docs")


@app.on_event("shutdown")
def on_shutdown() -> None:
    detener_scheduler()
    logger.info("[MS-GESTION] Apagado.")


@app.get("/", tags=["Salud"])
def raiz() -> dict:
    return {
        "servicio": settings.app_name,
        "version": settings.app_version,
        "estado": "operativo",
        "docs": "/docs",
    }


@app.get("/health", tags=["Salud"])
def health() -> dict:
    return {"status": "ok"}
