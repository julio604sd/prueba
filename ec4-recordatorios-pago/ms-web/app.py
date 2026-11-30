"""EC4 - MS-Web: Dashboard administrativo en Streamlit (puerto 8501).

Consume la API REST de MS-Gestión vía requests.
Pestañas: 📋 Clientes | 💰 Deudas | 📊 Historial
"""
import os
from datetime import date, datetime
from typing import Any, Dict, List, Optional

import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("MS_GESTION_URL", "http://ms-gestion:8001")
API = f"{API_URL}/api/v1"
TIMEOUT = 10

st.set_page_config(
    page_title="EC4 - Recordatorios de Pago",
    page_icon="💳",
    layout="wide",
)


# ------------------------- Helpers HTTP -----------------------------
def api_get(path: str, params: Optional[dict] = None) -> Optional[Any]:
    try:
        r = requests.get(f"{API}{path}", params=params, timeout=TIMEOUT)
        if r.status_code == 200:
            return r.json()
        st.error(f"Error GET {path}: {r.status_code} - {r.text[:200]}")
    except requests.exceptions.RequestException as exc:
        st.error(f"No se pudo conectar con MS-Gestión ({API_URL}): {exc}")
    return None


def api_post(path: str, body: dict) -> Optional[Any]:
    try:
        r = requests.post(f"{API}{path}", json=body, timeout=TIMEOUT)
        if r.status_code in (200, 201):
            st.success("✅ Operación realizada correctamente.")
            return r.json()
        st.error(f"Error POST {path}: {r.status_code} - {r.text[:200]}")
    except requests.exceptions.RequestException as exc:
        st.error(f"Error de conexión: {exc}")
    return None


def api_put(path: str, body: dict) -> Optional[Any]:
    try:
        r = requests.put(f"{API}{path}", json=body, timeout=TIMEOUT)
        if r.status_code == 200:
            st.success("✅ Operación realizada correctamente.")
            return r.json()
        st.error(f"Error PUT {path}: {r.status_code} - {r.text[:200]}")
    except requests.exceptions.RequestException as exc:
        st.error(f"Error de conexión: {exc}")
    return None


def api_delete(path: str) -> bool:
    try:
        r = requests.delete(f"{API}{path}", timeout=TIMEOUT)
        if r.status_code == 200:
            st.success("🗑️ Eliminado correctamente.")
            return True
        st.error(f"Error DELETE {path}: {r.status_code} - {r.text[:200]}")
    except requests.exceptions.RequestException as exc:
        st.error(f"Error de conexión: {exc}")
    return False


# ------------------------------ UI ----------------------------------
st.title("💳 EC4 — Módulo Inteligente de Recordatorios de Pago")
st.caption(
    f"Microservicio web → consumiendo API de MS-Gestión en `{API_URL}`"
)

tab_clientes, tab_deudas, tab_historial = st.tabs(
    ["📋 Clientes", "💰 Deudas", "📊 Historial"]
)

# ========================= PESTAÑA 1: CLIENTES ======================
with tab_clientes:
    st.subheader("➕ Crear cliente")
    with st.form("form_cliente", clear_on_submit=True):
        c1, c2 = st.columns(2)
        nombre = c1.text_input("Nombre *", placeholder="Juan")
        apellido = c2.text_input("Apellido *", placeholder="Pérez")
        c3, c4 = st.columns(2)
        dni = c3.text_input("DNI *", placeholder="70012345")
        telefono = c4.text_input("Teléfono", placeholder="987654321")
        c5, c6 = st.columns(2)
        email = c5.text_input("Email", placeholder="juan@example.com")
        chat_raw = c6.text_input(
            "Telegram chat_id (opcional)", placeholder="123456789"
        )
        enviado = st.form_submit_button("Guardar cliente")

        if enviado:
            if not nombre or not apellido or not dni:
                st.warning("Nombre, Apellido y DNI son obligatorios.")
            else:
                payload: Dict[str, Any] = {
                    "nombre": nombre,
                    "apellido": apellido,
                    "dni": dni,
                    "email": email or None,
                    "telefono": telefono or None,
                    "telegram_chat_id": int(chat_raw) if chat_raw.strip().isdigit() else None,
                    "estado": "activo",
                }
                if api_post("/clientes/", payload):
                    st.rerun()

    st.divider()
    st.subheader("📄 Lista de clientes")
    clientes = api_get("/clientes/") or []
    if clientes:
        df_clientes = pd.DataFrame(clientes)
        columnas = [
            "id", "nombre", "apellido", "dni", "email",
            "telefono", "telegram_chat_id", "estado",
        ]
        for col in columnas:
            if col not in df_clientes.columns:
                df_clientes[col] = None
        st.dataframe(df_clientes[columnas], use_container_width=True)

        st.write("**Eliminar cliente:**")
        opciones = {
            f"{c['id']} - {c['nombre']} {c['apellido']} (DNI {c['dni']})": c["id"]
            for c in clientes
        }
        seleccion = st.selectbox(
            "Selecciona el cliente a eliminar",
            list(opciones.keys()),
            key="sel_cliente_del",
        )
        if st.button("🗑️ Eliminar cliente seleccionado"):
            if api_delete(f"/clientes/{opciones[seleccion]}"):
                st.rerun()
    else:
        st.info("No hay clientes registrados todavía.")

# ========================== PESTAÑA 2: DEUDAS =======================
with tab_deudas:
    st.subheader("➕ Crear deuda")
    clientes = api_get("/clientes/") or []
    if not clientes:
        st.warning("Primero registra al menos un cliente.")
    else:
        mapa_clientes = {
            f"{c['id']} - {c['nombre']} {c['apellido']}": c["id"] for c in clientes
        }
        with st.form("form_deuda", clear_on_submit=True):
            c1, c2 = st.columns(2)
            cli_sel = c1.selectbox("Cliente *", list(mapa_clientes.keys()))
            monto = c2.number_input("Monto (S/.) *", min_value=0.01, value=100.00, step=50.0)
            c3, c4 = st.columns(2)
            descripcion = c3.text_input(
                "Descripción", placeholder="Cuota 3 crédito vehicular"
            )
            fecha_venc = c4.date_input("Fecha de vencimiento *", value=date.today())
            enviada = st.form_submit_button("Guardar deuda")

            if enviada:
                payload = {
                    "cliente_id": mapa_clientes[cli_sel],
                    "monto": float(monto),
                    "descripcion": descripcion or None,
                    "fecha_vencimiento": fecha_venc.isoformat(),
                }
                if api_post("/deudas/", payload):
                    st.rerun()

    st.divider()
    st.subheader("📄 Lista de deudas")
    deudas = api_get("/deudas/") or []
    if deudas:
        df_deudas = pd.DataFrame(deudas)
        colores = {
            "pendiente": "blue",
            "vencida": "orange",
            "en_mora": "red",
            "pagada": "green",
        }

        def pintar_estado(estado: str) -> str:
            return colores.get(str(estado), "black")

        mostrar = df_deudas[
            ["id", "cliente_id", "monto", "descripcion",
             "fecha_vencimiento", "estado", "dias_atraso"]
        ].copy()
        styler = mostrar.style.applymap(
            lambda v: f"color: {pintar_estado(v)}; font-weight: bold",
            subset=["estado"],
        )
        st.dataframe(styler, use_container_width=True)

        st.write("**Marcar deuda como pagada:**")
        impagas = [d for d in deudas if d.get("estado") != "pagada"]
        if impagas:
            opciones = {
                f"Deuda {d['id']} — {d.get('descripcion') or 's/d'} "
                f"(S/. {d['monto']}, cliente {d['cliente_id']})": d["id"]
                for d in impagas
            }
            sel = st.selectbox("Selecciona la deuda pagada", list(opciones.keys()))
            if st.button("✔️ Marcar como pagada"):
                if api_put(f"/deudas/{opciones[sel]}/estado", {"estado": "pagada"}):
                    st.rerun()
        else:
            st.success("Todas las deudas están pagadas 🎉")
    else:
        st.info("No hay deudas registradas todavía.")

# ======================== PESTAÑA 3: HISTORIAL ======================
with tab_historial:
    st.subheader("🕓 Historial de notificaciones")

    f1, f2, f3 = st.columns(3)
    tipo_filtro = f1.selectbox(
        "Filtrar por tipo",
        ["(todos)", "recordatorio", "respuesta_ia", "alerta"],
    )
    desde = f2.date_input("Desde", value=date.today() - pd.Timedelta(days=30))
    hasta = f3.date_input("Hasta", value=date.today())

    params: Dict[str, Any] = {}
    if tipo_filtro != "(todos)":
        params["tipo"] = tipo_filtro
    params["desde"] = desde.isoformat()
    params["hasta"] = hasta.isoformat()

    notificaciones = api_get("/notificaciones/", params=params) or []
    if notificaciones:
        df_not = pd.DataFrame(notificaciones)
        st.dataframe(
            df_not[["id", "cliente_id", "deuda_id", "tipo", "mensaje", "canal", "estado", "fecha"]],
            use_container_width=True,
        )
    else:
        st.info("No hay notificaciones en el rango seleccionado.")

    st.divider()
    st.subheader("📊 Deudas por estado")
    deudas = api_get("/deudas/") or []
    if deudas:
        conteo = pd.Series([d.get("estado", "sin_estado") for d in deudas])
        df_bar = conteo.value_counts().rename_axis("estado").reset_index(name="cantidad")
        st.bar_chart(df_bar.set_index("estado"))
        col_a, col_b = st.columns(2)
        col_a.metric("Total de deudas", len(deudas))
        col_b.metric(
            "Monto total pendiente",
            f"S/. {sum(float(d['monto']) for d in deudas if d.get('estado') != 'pagada'):.2f}",
        )
    else:
        st.info("Sin datos para graficar.")
