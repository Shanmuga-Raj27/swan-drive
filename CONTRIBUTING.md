# Contributing to Swan Drive

Thank you for your interest in contributing to **Swan Drive**! Swan Drive is an open-source, learning-oriented cloud document workspace and Retrieval-Augmented Generation (RAG) knowledge base. Whether you are fixing a bug, refining the UI, optimizing retrieval, improving documentation, or auditing security, your contributions are welcome.

---

## 📚 Guide Index

This file is the canonical starting point for contributors. Detailed topic guides live in [`Contributions/`](Contributions/):

- [`Contributions/Project Rules & Overview/project-overview.md`](Contributions/Project%20Rules%20&%20Overview/project-overview.md) — Project goals, architecture, and core capabilities
- [`Contributions/Project Rules & Overview/project-rules.md`](Contributions/Project%20Rules%20&%20Overview/project-rules.md) — Branching rules, dependency discipline, and PR expectations
- [`Contributions/Frontend guide/frontend-guide.md`](Contributions/Frontend%20guide/frontend-guide.md) — Material UI standards, visual identity, and verification checklist
- [`Contributions/Security guide/security-guide.md`](Contributions/Security%20guide/security-guide.md) — Security review areas and responsible disclosure
- [`Contributions/Project Rules & Overview/local-setup-guide.md`](Contributions/Project%20Rules%20&%20Overview/local-setup-guide.md) — Alternative zero-cost setup using free-tier cloud services (Backblaze B2, Upstash, Qdrant Cloud, Resend)

---

## 🚀 Local Setup with Docker (Recommended)

Run the entire backing infrastructure locally using [`docker-compose.local.yml`](docker-compose.local.yml) and [`others/.env.local.example`](others/.env.local.example) without needing Backblaze B2, Qdrant Cloud, Upstash, or Resend accounts.

> **Note:** Keep [`docker-compose.yml`](docker-compose.yml) untouched—it is reserved for production backend deployment.

### 1. Prerequisites

- **Git**
- **Docker** & **Docker Compose** (v2+)
- **Python 3.12+** & **[`uv`](https://docs.astral.sh/uv/)** (for running the backend locally)
- **Node.js (v18+ or v20+) & npm** (for running the frontend locally)

### 2. Fork, Clone & Create a Feature Branch

Contributors must always work on a dedicated **feature branch**—never commit directly to or open PRs from `main`.

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/Personal_Knowledge_Base.git
cd Personal_Knowledge_Base
git remote add upstream https://github.com/Shanmuga-Raj27/swan-drive.git

git switch main
git fetch upstream
git merge --ff-only upstream/main
git switch -c feature/your-feature-name
```

Branch naming conventions:
- `feature/<name>` — New features or enhancements
- `fix/<name>` — Bug fixes
- `docs/<name>` — Documentation updates
- `refactor/<name>` — Code restructuring without changing behavior

### 3. Configure Local Environment

Copy the local contributor template to `others/.env` (both the backend and Vite read from `others/.env`, and it is gitignored):

```bash
cp others/.env.local.example others/.env
```

Default values in [`others/.env.local.example`](others/.env.local.example) work out of the box with `docker-compose.local.yml`:
- **PostgreSQL:** `localhost:5432` (`swandrive` / `swandrive_dev` / `personal_knowledge_base`)
- **Qdrant:** `http://localhost:6333` (unauthenticated local mode)
- **Redis:** `redis://localhost:6379/0`
- **MinIO (S3-compatible):** `http://localhost:9000` (API) & `http://localhost:9001` (Console, credentials `minioadmin` / `minioadmin`, bucket `swandrive-local` auto-created with CORS for `http://localhost:5173` and `http://127.0.0.1:5173`)
- **OTP Mode:** `APP_ENV=development` and `OTP_DELIVERY_MODE=console`
- **Frontend API URL:** `VITE_API_URL=http://localhost:8000` (keep this as `http://localhost:8000` locally, not `/backend`)

#### Optional: Enable Semantic Search & Swan AI Chat (`GEMINI_API_KEY`)
- **Without `GEMINI_API_KEY`:** Registration/OTP, login, file uploads/views/deletes, and **SQL keyword fallback search** all work locally. Background vector/RAG indexing will fail gracefully (`FAILED` / `FAILED_RETRYABLE`) until a key is provided.
- **With `GEMINI_API_KEY`:** Get a free key at [Google AI Studio](https://aistudio.google.com) and set `GEMINI_API_KEY=...` in `others/.env` to enable `gemini-embedding-2` semantic search and streaming Swan AI RAG answers.

### 4. Start Local Infrastructure

From the repository root:

```bash
docker compose -f docker-compose.local.yml up -d
```

Wait until all services (`postgres`, `qdrant`, `redis`, `minio`) are healthy and `minio-init` has completed:

```bash
docker compose -f docker-compose.local.yml ps
```

### 5. Run Migrations & Start the Backend

In terminal 1:

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

- API base URL: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/system/ping`

*(Alternative — Containerized Backend)*: If you prefer not to install Python/`uv` on your host (for example, for frontend-only work), run the optional `fullstack` profile instead of step 5:

```bash
docker compose -f docker-compose.local.yml --profile fullstack up -d --build
```

### 6. Start the Frontend

In terminal 2:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`.

### 7. Testing Registration & OTP Verification Locally

Swan Drive runs the full two-step registration flow (`POST /auth/register` → Redis HMAC staging → `POST /auth/verify-otp` atomic Lua verification) locally without sending real emails:

- **`OTP_DELIVERY_MODE=console` (default in `.env.local.example`):**
  1. Register in the UI at `http://localhost:5173` (or via `/docs`).
  2. Look in your backend terminal (or `docker compose -f docker-compose.local.yml logs -f backend` if using `--profile fullstack`) for:
     ```text
     WARNING: [DEV OTP] mode=console email=you@example.com otp=123456
     ```
  3. Enter that 6-digit code in the verification screen.
- **`OTP_DELIVERY_MODE=dev_fixed` (optional):**
  Set `OTP_DELIVERY_MODE=dev_fixed` in `others/.env` (with `APP_ENV=development`) to always generate `DEV_FIXED_OTP` (default `123456`) while still exercising Redis storage, HMAC hashing, cooldowns, and Lua verification.

> **Production Guardrail:** Non-`resend` OTP modes are strictly blocked at startup and runtime whenever `APP_ENV=production`.

### 8. Known Local Behavior & Caveats

- **`.docx` Online Preview:** Clicking **View** on a `.docx` file opens `https://view.officeapps.live.com/op/view.aspx?src=...`, which is a Microsoft cloud service and cannot fetch `http://localhost:9000` MinIO presigned URLs. Viewing `.pdf`, `.md`, `.txt`, and other browser-native files works directly.
- **Prefer Cloud Free Tiers Instead of Docker?** Follow [`Contributions/Project Rules & Overview/local-setup-guide.md`](Contributions/Project%20Rules%20&%20Overview/local-setup-guide.md).

---

## 🛠️ Coding & Architecture Standards

### Backend (`backend/`)
- **Stack:** Python 3.12+, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, `google-genai`, `qdrant-client`, `boto3`, `redis`.
- **Multi-Tenant Isolation:** Every database query, file lookup, cache key, and Qdrant filter/deletion must strictly enforce the authenticated user's ID.
- **Database Changes:** Always express schema changes cleanly via Alembic migrations (`backend/alembic/versions/`) matching `backend/app/database/db_models.py`.
- **Dependency Discipline:** Reuse existing dependencies in `backend/pyproject.toml`; ask maintainers before introducing new packages.

### Frontend (`frontend/`)
- **Pure JavaScript Only:** Write `.js` and `.jsx` files only—TypeScript is not used.
- **Material UI Only + Zero CSS:** Style exclusively using `@mui/material`, `@mui/icons-material`, the `sx` prop, and theme tokens in `frontend/src/theme.js`. **Never** create or import `.css`, `.scss`, `.module.css`, Tailwind, or Bootstrap.
- **Strict Separation of Concerns:**
  - `frontend/src/apis/` — All Axios / network calls (never call Axios directly inside components or pages)
  - `frontend/src/services/` — Pure domain rules, selection limits, formatting, `localStorage` helpers
  - `frontend/src/context/` — Shared cross-page React Context
  - `frontend/src/components/` & `frontend/src/pages/` — Presentation and local UI state only
- **Design & Accessibility:** Verify Light and Dark modes plus mobile (`375px–430px`), tablet (`768px`), and desktop viewports.

### AI Tools & Playwright MCP
- You are welcome to use AI coding assistants and Playwright MCP for development and responsive UI testing. Always review generated code carefully for architecture compliance, tenant isolation, and secrets safety.

---

## 🧪 Running Tests & Linters

Before committing or opening a pull request:

```bash
# Backend unit & integration tests
cd backend
uv run pytest

# Frontend lint & unit tests
cd frontend
npm run lint
npm run test
npm run build
```

---

## 🔒 Security & Privacy

- **Never commit secrets:** Do not commit `.env`, `others/.env`, API keys, passwords, tokens, or `aws-secret/` files.
- **Keep docs clean:** Use safe placeholders and repository-relative paths in all documentation and PR descriptions.
- **Reporting vulnerabilities:** Do **not** open public issues for security bugs. Follow [`SECURITY.md`](SECURITY.md) and [`Contributions/Security guide/security-guide.md`](Contributions/Security%20guide/security-guide.md).

---

## 📬 Pull Request Checklist

1. Work on a dedicated feature branch (never `main`).
2. Use clear commit messages (e.g., `feat(auth): add local console OTP delivery`).
3. Verify `uv run pytest` (backend) and `npm run lint && npm run test` (frontend) pass.
4. Add a concise summary note inside `documentation/` describing what changed (per [`Contributions/Project Rules & Overview/project-rules.md`](Contributions/Project%20Rules%20&%20Overview/project-rules.md)).
5. Include before-and-after screenshots for UI changes.
6. Keep PR descriptions focused on the problem solved, approach taken, and how you tested it.
