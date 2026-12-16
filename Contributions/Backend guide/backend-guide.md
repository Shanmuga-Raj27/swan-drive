# Swan Drive — Backend Development & General Rules Guide

Welcome to the **Swan Drive Backend Guide**! Whether you are fixing a bug, tightening API validation, improving performance, or refactoring routes and services, this guide outlines the backend architecture, general rules, and PR expectations.

---

## 🎨 Contributor Freedom & Architecture Boundaries

- **Code in Your Own Style:** Write clean, idiomatic Python in your own style. We do not enforce rigid boilerplate or line-by-line syntax rules.
- **Maintain Layer Separation:** Respect the backend's separation of concerns:
  - **Routes (`backend/app/apis/routes/`):** Keep route handlers thin—handle authentication, request validation, HTTP status codes, and response shaping. Avoid placing heavy SQL queries, Qdrant/Redis calls, or business logic directly inside routes.
  - **Services (`backend/app/services/`):** Place core business logic and external integrations here (S3/B2, Qdrant, Upstash Redis, Resend, and the RAG pipeline).
  - **Schemas (`backend/app/schemas/`):** Define Pydantic request/response models and shared enums (`enums.py`).
  - **Database (`backend/app/database/`):** Keep SQLAlchemy 2 ORM models (`db_models.py`) and engine/session setup (`database.py`) isolated here.
  - **Workers (`backend/app/workers/`):** Keep asynchronous background processing (`indexing_worker.py`, `rag_worker.py`) decoupled from HTTP request lifecycles.
  - **Core & Auth (`backend/app/core/`, `backend/app/auth/`):** Centralize settings (`config.py`), Argon2id/JWT helpers (`security.py`), and FastAPI auth dependencies (`auth_dependencies.py`).

---

## 🌿 Branching Requirement

- **Feature Branches Required:** Always create a dedicated **feature branch** (such as `feature/your-feature-name` or `fix/your-fix-name`).
- **Never Submit from Main:** Pull requests must originate from your feature branch into Swan Drive's `main` branch. Never commit directly to `main`.

---

## 🛠️ Backend Quick Start

For full repository setup, environment templates, and Docker or free-tier cloud configuration, see the [Contributing Guide](../../CONTRIBUTING.md) and the [Local Setup Overview](../Local_setup_guide/local-setup-overview.md).

- **Install Dependencies:** Inside `backend/`, run `uv sync` (or use `backend/requirements.txt`).
- **Start Development Server:** Inside `backend/`, run `uvicorn main:app --host 127.0.0.1 --port 8000 --reload`
- **Interactive API Docs:** Open `http://127.0.0.1:8000/docs` (Swagger UI).

---

## 💻 Technology Stack & Dependency Discipline

- **Runtime & Framework:** Python 3.12, FastAPI, Pydantic v2.
- **Database & Migrations:** PostgreSQL (`psycopg[binary]`), SQLAlchemy 2, Alembic (`backend/alembic/versions/`).
- **Storage, Cache & Search:** AWS S3 / Backblaze B2 (or local RustFS), Upstash Redis (REST), Qdrant Cloud.
- **Auth & Email:** Argon2id (`pwdlib` / `passlib`), PyJWT (`HS256`), Resend REST API.
- **Document & AI Pipeline:** PyMuPDF (`pymupdf`), Google GenAI SDK (`google-genai`).
- **Dependency Discipline:** Do **not** add new packages or dependencies (`pip install`, `uv add`, etc.) without explicit maintainer approval. Solve tasks using existing project dependencies whenever possible.

---

## 🤖 AI Coding Agents & Mandatory Testing

- **Any AI Coding Agent Allowed:** Backend developers are welcome to use **any AI coding agents**, LLMs, or coding assistants to speed up development, debugging, and refactoring.
- **Review Everything:** Always read, understand, and verify AI-generated code against project conventions before committing.
- **Manual Testing Before PR (Mandatory):**
  - You **must test everything manually** before opening a pull request—do not rely solely on AI-generated code or mocked tests.
  - Start the backend locally and verify the affected endpoints, status codes, and edge cases using Swagger UI (`/docs`), `curl`, or the frontend app.
  - Run relevant automated tests (`pytest`) for the modules you touched to confirm there are no regressions.

---

## 🔒 Security, Privacy & Schema Rules

- **Strict Multi-Tenant Isolation:** Every database query, presigned S3 key check, and Qdrant vector query/deletion must be strictly scoped to the authenticated user (`current_user.id`).
- **Safe Error Handling:** Never return raw internal exceptions (`str(exc)`), database details, or stack traces in HTTP error responses. Log full details server-side and return clean, generic messages to clients.
- **Never Commit Secrets:** Never read, log, or commit `.env` files, API keys, database credentials, or private keys. Reference `others/.env.example` or `others/.env.local.example` for environment variable names, and use safe placeholders (e.g., `YOUR_API_KEY`) in docs.
- **Critical Changes Require Discussion:** Before modifying database schemas (`db_models.py`), creating Alembic migrations, changing auth/security flows, or deleting substantial code blocks, align with maintainers in the issue or PR first.

---

## 📝 Documentation & Pull Request Checklist

Before submitting your pull request:
1. Confirm your work is on a descriptive **feature branch** (not `main`).
2. Verify all changes were **tested manually** against a running local backend (plus relevant `pytest` checks).
3. Confirm no `.env` files, secrets, new unapproved dependencies, or personal machine paths were introduced.
4. **Document your changes:** Clearly describe **what changes were made** and how you tested them in your **PR description**, and/or write a short summary document inside the `documentation/` folder.
