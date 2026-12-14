# Contributing to Swan Drive

Thank you for your interest in contributing to **Swan Drive**! Swan Drive is an open-source cloud document workspace and Retrieval-Augmented Generation (RAG) knowledge base.

---

## 📚 Repository & Guide Navigation

Start here to navigate the contributor documentation in [Contributions Folder](Contributions/):

- [Local Setup Guides Folder](Contributions/Local_setup_guide/)
  - [Local Setup Overview](Contributions/Local_setup_guide/local-setup-overview.md) — Compare local development options
  - [Fully Local Docker Setup Guide](Contributions/Local_setup_guide/fully_local.md) — Zero-cloud Docker setup (`postgres`, `qdrant`, `redis`, `rustfs`, `backend`) + common Docker operations
  - [Free-Tier Cloud Setup Guide](Contributions/Local_setup_guide/free_cloud.md) — Production-style local dev using free cloud APIs + local/Prisma PostgreSQL
- [Project Rules & Overview Folder](Contributions/Project%20Rules%20&%20Overview/)
  - [Project Overview](Contributions/Project%20Rules%20&%20Overview/project-overview.md) — Project goals, architecture, and core capabilities
  - [Project Rules](Contributions/Project%20Rules%20&%20Overview/project-rules.md) — Branching rules, dependency discipline, and PR expectations
- [Frontend Guide](Contributions/Frontend%20guide/frontend-guide.md) — Material UI standards, visual identity, and verification checklist
- [Security Guide](Contributions/Security%20guide/security-guide.md) — Security review areas and responsible disclosure

---

## 🌿 Git Workflow (Fork, Branch & Pull Request)

Contributors must always work on a dedicated **feature branch**—never commit directly to or open PRs from `main`.

### 1. Fork & Clone

Clone your fork:
```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/swan-drive.git
```

Enter the project directory:
```bash
cd swan-drive
```

Add the official upstream remote:
```bash
git remote add upstream https://github.com/Shanmuga-Raj27/swan-drive.git
```

Verify your remotes:
```bash
git remote -v
```

### 2. Sync `main` & Create a Branch

Switch to `main`:
```bash
git switch main
```

Fetch upstream changes:
```bash
git fetch upstream
```

Fast-forward your local `main`:
```bash
git merge --ff-only upstream/main
```

Create and switch to your feature branch:
```bash
git switch -c feature/your-feature-name
```

Branch naming conventions:
- `feature/<name>` — New features or enhancements
- `fix/<name>` — Bug fixes
- `docs/<name>` — Documentation updates
- `refactor/<name>` — Code restructuring without changing behavior

### 3. Commit & Push

Check modified files:
```bash
git status
```

Stage your changes:
```bash
git add <modified-files>
```

Commit with a clear message:
```bash
git commit -m "feat(scope): concise description of changes"
```

Push your feature branch to your fork:
```bash
git push -u origin feature/your-feature-name
```

### 4. Open a Pull Request
1. Open a Pull Request on GitHub from your fork's feature branch into `Shanmuga-Raj27/swan-drive` (`main`).
2. Describe the problem solved, approach taken, and how you tested it.

---

## 🔐 Dev OTP Mode (Fixed `123456` / Console)

Swan Drive runs the full two-step registration flow (`POST /auth/register` → Redis HMAC staging → `POST /auth/verify-otp` atomic Lua verification) locally without needing real email delivery:

- **Fixed OTP (`dev_fixed`):** Set `APP_ENV=development`, `OTP_DELIVERY_MODE=dev_fixed`, and `DEV_FIXED_OTP=123456` in `others/.env` to always use `123456` during local testing.
- **Console OTP (`console`):** Default in `others/.env.local.example`—logs the generated 6-digit OTP to backend logs (`docker compose -f docker-compose.local.yml logs -f backend` or your local Uvicorn terminal).

> **Production Guardrail:** `Non-resend` OTP modes are strictly blocked whenever `APP_ENV=production`.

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

# Frontend lint, unit tests & build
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
