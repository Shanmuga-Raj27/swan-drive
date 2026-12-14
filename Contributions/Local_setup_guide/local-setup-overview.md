# Swan Drive — Local Setup Guide Overview

Choose one of the two supported ways to run **Swan Drive** locally at **zero cost**:

| Setup Option | Best For | Services Used | Env Template | Detailed Guide |
| :--- | :--- | :--- | :--- | :--- |
| **Option 1: Fully Local Docker Setup (Recommended)** | Fastest onboarding with **no external accounts** (2 Docker commands + 2 npm commands) | Docker (`postgres`, `qdrant`, `redis`, `rustfs`) via [docker-compose.local.yml](../../docker-compose.local.yml) + `--profile fullstack` backend | [others/.env.local.example](../../others/.env.local.example) | [Fully Local Docker Setup Guide](fully_local.md) |
| **Option 2: Free-Tier Cloud Setup (Production-Style)** | Running locally against free-tier cloud APIs + your own local PostgreSQL (or Prisma Postgres) | Local/Prisma PostgreSQL + Backblaze B2 + Upstash Redis + Qdrant Cloud + Resend | [others/.env.example](../../others/.env.example) | [Free-Tier Cloud Setup Guide](free_cloud.md) |

> **Note on AI Features:** In both setups, registration/OTP, login, file upload/view/delete, and SQL keyword fallback search work without a Gemini key. Add a free `GEMINI_API_KEY` from [Google AI Studio](https://aistudio.google.com) to enable semantic vector search and **Swan AI** RAG Q&A.

---

## 🔗 Related Contributor Docs

- [Contributing Guide](../../CONTRIBUTING.md) — File navigation, Git fork/branch/PR workflow, fixed dev OTP (`123456`), coding standards, and test commands.
- [Project Overview](../Project%20Rules%20&%20Overview/project-overview.md) — Project goals, architecture, and core capabilities.
- [Project Rules](../Project%20Rules%20&%20Overview/project-rules.md) — Branching rules, dependency discipline, and PR expectations.
