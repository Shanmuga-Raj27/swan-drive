# Swan Drive — Fully Local Docker Setup Guide

Run the **entire Swan Drive stack locally** using [`docker-compose.local.yml`](../../docker-compose.local.yml) and [`others/.env.local.example`](../../others/.env.local.example) with **zero external cloud accounts** required for authentication, file storage, or SQL keyword search.

> **Note:** Keep [`docker-compose.yml`](../../docker-compose.yml) untouched—it is reserved for production backend deployment.

---

## ⚡ Quick Start

From the repository root:

1. Create your local environment file:
```bash
cp others/.env.local.example others/.env
```

2. Start all backing services + containerized backend:
```bash
docker compose -f docker-compose.local.yml --profile fullstack up -d --build
```

In a **second terminal**, start the frontend:

```bash
cd frontend
npm ci
npm run dev
```

Open **`http://localhost:5173`**.

---

### `Optional` — Running the backend directly on your host instead of inside Docker:

If you already have Python 3.12+ locally, you can run only the infrastructure containers 

```bash 
docker compose -f docker-compose.local.yml up -d
``` 
and start the backend manually:

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

---

## 📦 Local Services & Ports

Default values in [`others/.env.local.example`](../../others/.env.local.example) work out of the box with `docker-compose.local.yml`. Non-default host ports are used to avoid colliding with existing local databases/services:

| Service | Host URL / Port | Notes |
| :--- | :--- | :--- |
| **Frontend (Vite)** | `http://localhost:5173` | Keep `VITE_API_URL=http://localhost:8000` locally |
| **Backend (FastAPI)** | `http://localhost:8000` | Swagger UI at `/docs`, health check at `/system/ping` |
| **PostgreSQL** | `localhost:5433` | User `swandrive`, password `swandrive_dev`, DB `personal_knowledge_base` |
| **Qdrant** | `http://localhost:6343` | Unauthenticated local mode (`6344` gRPC) |
| **Redis** | `redis://localhost:6380/0` | Local Redis 7 |
| **RustFS (S3)** | `http://localhost:9010` (API), `http://localhost:9011` (Console) | Credentials `rustfsadmin` / `rustfsadmin`; bucket `swandrive-local` auto-created with CORS for `localhost:5173` & `127.0.0.1:5173` |

---

## 🔐 Local OTP & Optional Gemini Key

- **OTP Verification (`console` / `dev_fixed`):**
  - Default `OTP_DELIVERY_MODE=console` prints the 6-digit OTP in backend logs (`docker compose -f docker-compose.local.yml logs -f backend`).
  - Set `OTP_DELIVERY_MODE=dev_fixed` in `others/.env` to always use `DEV_FIXED_OTP=123456` while still exercising Redis HMAC staging and Lua verification.
- **Optional `GEMINI_API_KEY`:**
  - **Without a key:** Auth, OTP, file upload/view/delete, and SQL keyword search all work locally.
  - **With a free key** from [Google AI Studio](https://aistudio.google.com): Semantic search and **Swan AI** RAG Q&A are enabled.

---

## 🛠️ Common Docker Commands for Local Operations

Use these commands from the repository root to manage your local stack:

Check status of all local containers:
```bash
docker compose -f docker-compose.local.yml ps
```

View live backend logs (useful for console OTPs & API debugging):
```bash
docker compose -f docker-compose.local.yml logs -f backend
```

Stop all Docker backend container & all cloud & DB services without removing containers:
```bash
docker compose -f docker-compose.local.yml --profile fullstack stop
```

Start Docker backend container & all cloud & DB services:
```bash
docker compose -f docker-compose.local.yml --profile fullstack start
```

Stop all local cloud & database services:
```bash
docker compose -f docker-compose.local.yml stop
```

Start all local cloud & database services:
```bash
docker compose -f docker-compose.local.yml start
```

Access PostgreSQL interactive shell (`psql`) to inspect tables & data:
```bash
docker exec -it swandrive-local-postgres psql -U swandrive -d personal_knowledge_base
```

---

## ⚠️ Known Local Behavior

- **`.docx` Online Preview:** Clicking **View** on a `.docx` file opens `https://view.officeapps.live.com/op/view.aspx?src=...`, which is a Microsoft cloud service and cannot fetch `http://localhost:9010` RustFS presigned URLs. Viewing `.pdf`, `.md`, `.txt`, and other browser-native files works directly.
