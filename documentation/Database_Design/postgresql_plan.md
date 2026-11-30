# Migrating Swan Drive from MySQL to PostgreSQL

This guide walks through moving Swan Drive's relational database from AWS RDS MySQL 8 to PostgreSQL. We will test everything locally on Kubuntu first, then cut over to **Prisma Postgres Cloud** (free tier) with minimal downtime and zero data loss.

Good news first: our codebase has **no** MySQL-specific raw SQL (`IFNULL`, backticks, `GROUP_CONCAT`, etc.), **no** `JSON` columns, and our status enums are stored as plain strings. Most of the work is swapping the driver, cleaning up a few MySQL-isms in the models and Alembic history, and configuring Prisma Postgres pooling properly.

---

## 1. What Actually Needs to Change (And Why)

Before touching any code, here are the only places where MySQL assumptions exist today:

- **Database driver (`backend/pyproject.toml`, `backend/requirements.txt`):** We currently use `pymysql`. We need `psycopg[binary]` instead. Note that `backend/Dockerfile` installs from `requirements.txt`, so we must re-export `requirements.txt` after updating `uv`.
- **MySQL column types (`backend/app/database/db_models.py`):** The `document_chunks` table imports `MEDIUMTEXT` and `BIGINT` from `sqlalchemy.dialects.mysql`. On PostgreSQL, `ChunkIdType` currently falls back to 32-bit `Integer` instead of `BigInteger`. Switching to standard `Text()` and `BigInteger().with_variant(Integer, "sqlite")` keeps PostgreSQL, SQLite tests, and MySQL all happy.
- **Timezone-aware dates (`backend/tests/unit/services/rag/test_persistence.py`):** MySQL returns naive `datetime` objects, while PostgreSQL `TIMESTAMPTZ` returns UTC-aware `datetime` objects. Comparing them directly raises a `TypeError` in Python, so we need to make the test comparison timezone-aware.
- **Case sensitivity (`backend/app/auth/auth_dependencies.py`, `backend/app/schemas/file.py`):** MySQL string equality is case-insensitive; PostgreSQL is case-sensitive. We should lowercase emails inside `get_user_by_email` and fix the lowercase `"pending"` default in `FileMetadataSchema.indexing_status` so it matches `"PENDING"`.
- **Alembic history (`backend/alembic/versions/`):** Older migrations reference MySQL's auto-generated foreign key name (`file_metadata_ibfk_1`) and use `server_default=sa.text('0')` on a boolean column, both of which fail on PostgreSQL. Because we are moving to a fresh PostgreSQL database, archiving the old revisions and generating one clean PostgreSQL baseline migration is much safer than patching 8 old files.

---

## 2. How Prisma Postgres Cloud Works with FastAPI

Prisma Postgres gives you **two** connection strings with the same credentials, and using the right one in each place matters:

1. **Pooled URL (`pooled.db.prisma.io:5432?sslmode=require`) → `DATABASE_URL`**
   - Use this for the running FastAPI / Gunicorn app.
   - It goes through Prisma's built-in **PgBouncer in transaction mode**, which protects the database from connection spikes on the free tier.
   - **Important:** `psycopg` v3 automatically creates server-side prepared statements after 5 queries, which breaks under PgBouncer transaction mode. In `backend/app/database/database.py`, we will pass `prepare_threshold=None` and use `NullPool` whenever `pooled.db.prisma.io` (or `DATABASE_USE_NULL_POOL=true`) is used.
2. **Direct URL (`db.prisma.io:5432?sslmode=require`) → `DIRECT_URL`**
   - Use this only for **Alembic migrations** (`backend/alembic/env.py`) and our **data migration script**.
   - Direct connections bypass PgBouncer and support schema changes and bulk loading cleanly.

**Two quick notes on Prisma Postgres:**
- Both URLs require `?sslmode=require`.
- Prisma's dashboard often gives URLs starting with `postgres://`, which SQLAlchemy 2 rejects. We will normalize `postgres://` and `postgresql://` to `postgresql+psycopg://` automatically in `config.py` and `alembic/env.py`.
- The free tier includes **2 GB storage** and **200,000 operations/month** (no time limit). Routing app traffic through `pooled.db.prisma.io` and keeping chunk inserts batched (`db.add_all`) keeps us well within those limits.

---

## 3. Step-by-Step Migration Plan

### Phase 1 — Swap Driver & Update Config
1. **Update Python packages** (inside `backend/`):
   ```bash
   cd backend
   uv remove pymysql
   uv add "psycopg[binary]>=3.2.0" "sqlalchemy>=2.0.52"
   uv export --format requirements-txt --no-hashes -o requirements.txt
   ```
2. **Update environment settings (`others/.env.example` & `backend/app/core/config.py`):**
   - Add `DIRECT_URL` (optional, used by Alembic) and `DATABASE_USE_NULL_POOL` (`false` locally, `true` for Prisma Pooled).
   - Lower local/direct pool defaults from `20 / 40` to `DATABASE_POOL_SIZE=5`, `DATABASE_MAX_OVERFLOW=5`, `DATABASE_POOL_RECYCLE=300`.
   - Auto-rewrite `postgres://` or `postgresql://` URLs to `postgresql+psycopg://`.
3. **Update engine & Alembic wiring (`backend/app/database/database.py`, `backend/alembic/env.py`):**
   - In `database.py`, switch between `NullPool` (+ `prepare_threshold=None`) for `pooled.db.prisma.io` and `QueuePool` for local PostgreSQL, and guard the pool-checkout listener when `NullPool` is active.
   - In `alembic/env.py`, read `DIRECT_URL` first (falling back to `DATABASE_URL`) and escape `%` characters in passwords so ConfigParser doesn't crash.

### Phase 2 — Clean Up Models, Queries & Tests
- `backend/app/database/db_models.py`: Remove `sqlalchemy.dialects.mysql` imports; use `Text()` for `ChunkTextType` and `BigInteger().with_variant(Integer, "sqlite")` for `ChunkIdType`.
- `backend/app/auth/auth_dependencies.py`: Match `func.lower(User.email) == email.lower().strip()` in `get_user_by_email`.
- `backend/app/schemas/file.py`: Change `indexing_status` default from `"pending"` to `IndexingStatus.PENDING.value` (`"PENDING"`).
- `backend/app/workers/indexing_worker.py`: Tidy `== False` / `== None` to `.is_(False)` / `.is_(None)`.
- `backend/tests/unit/services/rag/test_persistence.py`: Normalize naive/aware datetimes before asserting `before <= completed <= after`.

### Phase 3 — Test Locally on Kubuntu PostgreSQL & Baseline Alembic
1. **Install PostgreSQL locally and create the dev database:**
   ```bash
   sudo apt update && sudo apt install -y postgresql postgresql-contrib
   sudo systemctl enable --now postgresql
   sudo -u postgres psql -c "CREATE USER swandrive_dev WITH PASSWORD '<local_dev_password>';"
   sudo -u postgres psql -c "CREATE DATABASE personal_knowledge_base OWNER swandrive_dev;"
   ```
2. **Point `others/.env` to local PostgreSQL:**
   ```dotenv
   DATABASE_URL=postgresql+psycopg://swandrive_dev:<local_dev_password>@localhost:5432/personal_knowledge_base
   DIRECT_URL=
   DATABASE_USE_NULL_POOL=false
   ```
3. **Archive old MySQL migrations and generate a clean PostgreSQL baseline:**
   ```bash
   cd backend
   mkdir -p alembic/versions_mysql_archive
   mv alembic/versions/*.py alembic/versions_mysql_archive/
   uv run alembic revision --autogenerate -m "initial_postgresql_baseline"
   uv run alembic upgrade head
   ```
4. **Verify tables and run the test suite:**
   ```bash
   cd backend
   uv run pytest
   ```
   Also run the API locally (`uvicorn main:app --reload`) and verify login, file upload/list, search fallback, and `rag_phase5_smoke`.

### Phase 4 — Migrate Data & Cut Over to Prisma Postgres
1. **Run quick health checks on existing MySQL data before moving anything:**
   - Confirm no duplicate emails differ only by case (`SELECT LOWER(TRIM(email)), COUNT(*) FROM users GROUP BY 1 HAVING COUNT(*) > 1`).
   - Confirm no `document_chunks.clean_text` rows contain `0x00` NUL bytes (PostgreSQL rejects `\x00` in `TEXT`).
   - Confirm no orphaned rows exist in `file_metadata` or `document_chunks`.
2. **Prepare Prisma Postgres schema ahead of cutover:**
   - Set `DIRECT_URL` to `postgresql+psycopg://<user>:<password>@db.prisma.io:5432/postgres?sslmode=require` and run `uv run alembic upgrade head`.
3. **Cutover window (~2–5 minutes, zero data loss):**
   1. Snapshot AWS RDS MySQL, then pause backend writes (`docker compose stop backend` or enable Nginx maintenance mode).
   2. Run a Python SQLAlchemy ETL script from MySQL → Prisma `DIRECT_URL` (`db.prisma.io`) in dependency order: `users` → `file_metadata` → `user_corpus_state` → `document_chunks`. The script **must preserve existing primary keys** (`id`, `fileid`) because Qdrant vectors store `user_id` and `file_id`, strip any `\x00` bytes, lowercase emails, and uppercase `indexing_status`.
   3. **Reset PostgreSQL primary-key sequences** so new inserts don't hit duplicate-key errors:
      ```sql
      SELECT setval(pg_get_serial_sequence('users', 'id'), COALESCE((SELECT MAX(id) FROM users), 1), (SELECT EXISTS (SELECT 1 FROM users)));
      SELECT setval(pg_get_serial_sequence('file_metadata', 'fileid'), COALESCE((SELECT MAX(fileid) FROM file_metadata), 1), (SELECT EXISTS (SELECT 1 FROM file_metadata)));
      SELECT setval(pg_get_serial_sequence('document_chunks', 'id'), COALESCE((SELECT MAX(id) FROM document_chunks), 1), (SELECT EXISTS (SELECT 1 FROM document_chunks)));
      ```
   4. Verify row counts and `SUM(size_bytes)` / `SUM(corpus_revision)` match between MySQL and Prisma Postgres.
   5. Update `others/.env` on EC2 to use `pooled.db.prisma.io` for `DATABASE_URL`, `db.prisma.io` for `DIRECT_URL`, and `DATABASE_USE_NULL_POOL=true`, then deploy:
      ```bash
      docker compose --env-file ./others/.env up -d --build
      ```
   6. Smoke test login, file upload, search, and RAG chat on **Swan Drive**, and keep AWS RDS MySQL stopped (not deleted) for 7 days as an instant rollback safety net.
