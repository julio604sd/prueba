# 💳 EC4 — Módulo Inteligente de Recordatorios de Pago

Proyecto universitario con arquitectura de **microservicios desacoplados** y
comunicación **asíncrona Event-Driven mediante Redis Pub/Sub**, para una
empresa de cobranzas (créditos vehiculares, préstamos, ventas a plazos).

Reduce la morosidad enviando **recordatorios automatizados y personalizados
vía Telegram**, generados con **IA (Google Gemini)**.

---

## 🏗️ Arquitectura

```
┌─────────────┐     HTTP      ┌─────────────┐     SQL      ┌──────────┐
│   MS-WEB    │──────────────▶│  MS-GESTIÓN │─────────────▶│PostgreSQL│
│ (Streamlit) │               │  (FastAPI)  │              └──────────┘
└─────────────┘               └──────┬──────┘
                                     │ PUBLISH
                                     │ evento DEUDA_VENCIDA /
                                     │       DEUDA_PROXIMA_VENCER
                                     ▼
                              ┌──────────────┐
                              │    REDIS     │
                              │  (Pub/Sub)   │
                              └──────┬───────┘
                                     │ SUBSCRIBE
                                     ▼
                              ┌──────────────────────┐
                              │  MS-NOTIFICACIONES   │────▶ Google Gemini IA
                              │ (FastAPI + Bot TG +  │
                              │  Gemini IA)          │────▶ Telegram (cliente)
                              └──────────────────────┘
```

| Servicio            | Tecnología                        | Puerto |
|---------------------|-----------------------------------|--------|
| MS-Gestión          | FastAPI + SQLAlchemy + APScheduler| 8001   |
| MS-Notificaciones   | FastAPI + Bot Telegram + Gemini   | 8002   |
| MS-Web              | Streamlit                         | 8501   |
| PostgreSQL 15       | postgres:15-alpine                | 5432   |
| Redis 7             | redis:7-alpine (canal `eventos:cobranzas`) | 6379 |

### Flujo del evento

1. El **scheduler** (APScheduler, cada 1 min) busca deudas `pendiente` con
   vencimiento ≤ hoy+3 días.
2. Si ya venció → estado `vencida`/`en_mora`, actualiza `dias_atraso` y
   publica `DEUDA_VENCIDA`. Si faltan 1–3 días → `DEUDA_PROXIMA_VENCER`.
   Anti-duplicados: campo `notificada_ultima_fecha` (1 evento/día/deuda).
3. **MS-Notificaciones** (suscriptor Redis) recibe el evento, genera el
   mensaje con **Gemini**, lo envía por **Telegram** al `telegram_chat_id`
   y registra el log en `notificaciones_log` vía HTTP.

---

## 📁 Estructura

```
ec4-recordatorios-pago/
├── docker-compose.yml
├── .env.example
├── seed_data.sql          # se carga automáticamente en /docker-entrypoint-initdb.d
├── ms-gestion/            # API REST + scheduler + publicador Redis
├── ms-notificaciones/     # suscriptor Redis + bot Telegram + Gemini
└── ms-web/                # dashboard Streamlit
```

---

## 🚀 Instalación y ejecución (Docker)

Requisitos: Docker y Docker Compose.

```bash
git clone <tu-repositorio> && cd ec4-recordatorios-pago

# 1. Copiar variables de entorno y completar las claves
cp .env.example .env

# 2. Levantar todo (los 5 servicios)
docker-compose up --build -d

# 3. Ver logs de un servicio
docker-compose logs -f ms-gestion
docker-compose logs -f ms-notificaciones
```

> El archivo `seed_data.sql` se ejecuta **automáticamente** al iniciar
> PostgreSQL por primera vez (montado en `/docker-entrypoint-initdb.d`).
> Si ya existía el volumen de datos, recrea con:
> `docker-compose down -v && docker-compose up --build -d`

---

## 🔑 Obtener la API Key de Google Gemini

1. Ingresa a [https://aistudio.google.com/apikey](https://aistudio.google.com/apikey)
   con tu cuenta de Google.
2. Haz clic en **“Create API key”** y copia el valor.
   - Puede empezar con `AIzaSy...` o con `AQ.` (formato nuevo 2025):
     **ambos funcionan** con `google-generativeai`.
3. Ponla en `.env`: `GEMINI_API_KEY=AQ.xxxx...`

El código usa siempre la API moderna:

```python
import google.generativeai as genai
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-1.5-flash")
response = model.generate_content(prompt)
print(response.text)
```

---

## 🤖 Crear el bot de Telegram con @BotFather

1. En Telegram, busca **@BotFather** y envíale `/newbot`.
2. Elige nombre (ej: `EC4 Cobranzas`) y username (ej: `ec4_cobranzas_bot`,
   debe terminar en `bot`).
3. BotFather responde con el **token** (formato `123456:ABC-DEF...`).
4. Ponlo en `.env`: `TELEGRAM_BOT_TOKEN=123456:ABC-DEF...`
5. Reinicia: `docker-compose up --build -d`

---

## 🌐 URLs de acceso

| Recurso                    | URL                                   |
|----------------------------|---------------------------------------|
| Dashboard web (Streamlit)  | http://localhost:8501                 |
| API Swagger (MS-Gestión)   | http://localhost:8001/docs            |
| API raíz MS-Gestión        | http://localhost:8001/                |
| MS-Notificaciones (health) | http://localhost:8002/health          |
| Redis CLI                  | `docker exec -it ec4-redis redis-cli` |

---

## 🧪 Flujo de prueba sugerido

1. **Levantar todo**: `docker-compose up --build -d` y verificar los 5
   contenedores (`docker-compose ps`).
2. **Swagger**: abrir http://localhost:8001/docs — probar `GET /api/v1/clientes/`
   (deben verse los 5 clientes del seed).
3. **Obtener tu chat_id de Telegram**: escribe `/start` a tu bot; luego
   puedes ver el chat_id en los logs del bot o usando `getUpdates`.
   Alternativa rápida: crea/edita un cliente desde el dashboard e ingresa
   tu `telegram_chat_id` manualmente.
4. **Disparar el flujo**:
   - Opción A: desde el dashboard (pestaña Deudas) crea una deuda con fecha
     de vencimiento **ayer** para el cliente con tu chat_id. Espera ≤1 min:
     el scheduler publica `DEUDA_VENCIDA` → MS-Notificaciones genera el
     mensaje con Gemini y te lo envía por Telegram.
   - Opción B (inmediata): publicar manualmente en Redis:
     ```bash
     docker exec -it ec4-redis redis-cli PUBLISH eventos:cobranzas \
       '{"tipo":"DEUDA_VENCIDA","timestamp":"2026-11-30T12:00:00","data":{"cliente_id":1,"nombre_completo":"Juan Pérez","telegram_chat_id":TU_CHAT_ID,"deuda_id":1,"monto":500.0,"descripcion":"Cuota 3 crédito vehicular","fecha_vencimiento":"2026-11-28","dias_atraso":2}}'
     ```
5. **Consulta al bot**: escríbele `¿cuánto debo?` → Gemini responde con los
   datos reales de la base del cliente vinculado.
6. **Historial**: en http://localhost:8501 pestaña 📊 Historial verifica los
   logs (`recordatorio`, `respuesta_ia`) y el gráfico de deudas por estado.

### Datos semilla

| Cliente | DNI | Deuda | Estado |
|---------|-----|-------|--------|
| Juan Pérez | 70012345 | S/. 500 | vencida hace 2 días |
| María López | 70012346 | S/. 800 | por vencer en 1 día |
| Carlos Rodríguez | 70012347 | S/. 1200 | pagada |
| Ana García | 70012348 | S/. 350 | en mora (5 días) |
| Luis Torres | 70012349 | S/. 1500 | pendiente (15 días) |

---

## 🛠️ Ejecución local sin Docker (opcional)

```bash
# Requiere PostgreSQL y Redis locales
cd ms-gestion && pip install -r requirements.txt
DATABASE_URL=postgresql://cobranzas:cobranzas123@localhost:5432/cobranzas_db \
REDIS_HOST=localhost uvicorn app.main:app --port 8001

cd ms-notificaciones && pip install -r requirements.txt
REDIS_HOST=localhost MS_GESTION_URL=http://localhost:8001 \
uvicorn app.main:app --port 8002

cd ms-web && pip install -r requirements.txt
MS_GESTION_URL=http://localhost:8001 streamlit run app.py
```

## ✅ Tests

```bash
cd ms-gestion && pytest tests/ -v
cd ms-notificaciones && pytest tests/ -v
```

## Stack tecnológico

Python 3.11 · FastAPI 0.109 · Uvicorn · SQLAlchemy 2.0 · PostgreSQL 15 ·
Redis 7 (redis-py 5.0) · APScheduler 3.10 · python-telegram-bot 20.8 ·
google-generativeai 0.5 · Streamlit 1.30 · Pydantic 2.5 · Docker Compose
