"""Tests del MS-Gestión (esqueleto con httpx/TestClient).

Ejecutar: pytest tests/test_api.py
Requiere que la API esté corriendo en localhost:8001 o usar el TestClient.
"""
import os
import sys

import pytest

# Asegura que el paquete 'app' sea importable desde tests/
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture(scope="module")
def client():
    """TestClient de FastAPI sin tocar servicios externos reales."""
    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql://cobranzas:cobranzas123@localhost:5432/cobranzas_db",
    )
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_raiz(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "servicio" in r.json()


def test_swagger_disponible(client):
    r = client.get("/docs")
    assert r.status_code == 200
