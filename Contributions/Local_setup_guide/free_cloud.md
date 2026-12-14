# Swan Drive — Free-Tier Cloud Setup Guide (Production-Style Local Dev)

Run **Swan Drive** locally using the same cloud architecture as production (**Backblaze B2**, **Upstash Redis**, **Qdrant Cloud**, **Google Gemini**, **Resend**) paired with your own **local PostgreSQL** (or free-tier **Prisma Postgres**).

All third-party cloud services below offer **100% free tiers with no credit card required**:

| Service | Free Tier Allowance | Purpose in Swan Drive |
| :--- | :--- | :--- |
| **Backblaze B2** | 10 GB free cloud storage | S3-compatible document uploads and presigned URLs |
| **Upstash Redis** | 10,000 commands/day free | Serverless REST cache for RAG answers & rate limiting |
| **Qdrant Cloud** | 1 GB free vector cluster | High-dimensional vector storage & semantic search |
| **Google Gemini API** | Free tier rate limits | Document embeddings (`gemini-embedding-2`) and RAG generation (`gemini-3.5-flash-lite`) |
| **Resend** | 3,000 emails/month free | Transactional 6-digit OTP registration emails |
| **Local PostgreSQL / Prisma Postgres** | Free locally or Prisma Postgres free tier | Relational database for users, files, and chunks |

---

## 📋 Prerequisites

1. **Git**
2. **Python 3.12+** (with [`uv`](https://docs.astral.sh/uv/) or your own local Python virtual environment)
3. **Node.js (v18+ or v20+) & npm**
4. **PostgreSQL** running locally on port `5432` (native service or Docker container), or a free-tier **Prisma Postgres** cloud database

---

## ⚙️ Environment Configuration (`others/.env`)

From the repository root, copy the production/cloud template:

```bash
cp others/.env.example others/.env
```

Open `others/.env` and fill in your values:

### 1. Core Security & API URL
```env
APP_ENV=development
SECRET_KEY=your_random_secret_key_here
VITE_API_URL=http://localhost:8000
```
*(Generate a secret key with `openssl rand -hex 32`.)*

### 2. PostgreSQL Database (Local or Prisma Postgres)
```env
# Local PostgreSQL:
DATABASE_URL=postgresql+psycopg://your_username:your_password@localhost:5432/your_DB_name
DIRECT_URL=
DATABASE_USE_NULL_POOL=false

# Or Prisma Postgres Cloud (pooled URL for DATABASE_URL, direct URL for DIRECT_URL):
# DATABASE_URL=postgresql+psycopg://your_user:your_password@pooled.db.prisma.io:5432/postgres?sslmode=require
# DIRECT_URL=postgresql+psycopg://your_user:your_password@db.prisma.io:5432/postgres?sslmode=require
# DATABASE_USE_NULL_POOL=false
```

### 3. Backblaze B2 Storage
Create a free account at [backblaze.com/b2](https://www.backblaze.com/b2), create a bucket, and generate an **Application Key** with read/write access:
```env
AWS_ACCESS_KEY_ID=your_b2_key_id
AWS_SECRET_ACCESS_KEY=your_b2_application_key
AWS_REGION=your_bucket_region_here
AWS_ENDPOINT_URL=https://s3.your-region.backblazeb2.com
S3_BUCKET_NAME=your_bucket_name
S3_PRESIGNED_URL_EXPIRY=3600
```

### 4. Google Gemini API
Get a free API key at [aistudio.google.com](https://aistudio.google.com):
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_EMBEDDING_MODEL=gemini-embedding-2
GEMINI_GENERATION_MODEL=gemini-3.1-flash-lite,gemini-3.5-flash-lite,gemini-2.5-flash-lite,gemini-3-flash,gemma-4-26b-a4b-it
EMBEDDING_DIMENSIONS=768
```

### 5. Qdrant Cloud
Create a free 1 GB cluster at [cloud.qdrant.io](https://cloud.qdrant.io):
```env
QDRANT_HOST=https://your-cluster-id.eu-central.aws.cloud.qdrant.io:6333
QDRANT_API_KEY=your_qdrant_api_key_here
QDRANT_COLLECTION_NAME=document_vault
QDRANT_RAG_COLLECTION_NAME=document_chunks_v1
QDRANT_DISTANCE=COSINE
```

### 6. Upstash Redis
Create a free serverless Redis database at [console.upstash.com](https://console.upstash.com):
```env
RAG_CACHE_ENABLED=true
UPSTASH_REDIS_REST_URL=https://your-database.upstash.io
UPSTASH_REDIS_REST_TOKEN=your_upstash_rest_token_here
RAG_CACHE_TTL_SECONDS=3600
```

### 7. Resend (Email OTP Verification)
Sign up at [resend.com](https://resend.com) and generate an API key:
```env
OTP_DELIVERY_MODE=resend
RESEND_API_KEY=re_your_resend_api_key_here
RESEND_FROM_EMAIL=Swan Drive <onboarding@resend.dev>
```
> **Important:** In Resend's free testing mode, emails can only be delivered to the **same email address you used to register on Resend**. Alternatively, set `OTP_DELIVERY_MODE=dev_fixed` (`DEV_FIXED_OTP=123456`) when `APP_ENV=development` to skip real emails locally.

---

## 🐍 Backend & ⚛️ Frontend Startup

### Terminal 1 — Backend
```bash
cd backend
uv sync        
uv run alembic upgrade head
uv run uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
- API: `http://localhost:8000` · Swagger UI: `http://localhost:8000/docs` · Health: `http://localhost:8000/system/ping`

### Terminal 2 — Frontend
```bash
cd frontend
npm ci
npm run dev
```
- App: `http://localhost:5173`

---

## 🧪 Verify the Flow

1. Open `http://localhost:5173` and register (using your Resend account email if `OTP_DELIVERY_MODE=resend`, or `123456` if using `dev_fixed`).
2. Upload a small PDF, Markdown, or TXT file to verify Backblaze B2 presigned upload, PyMuPDF extraction, and Qdrant indexing.
3. Select the indexed file and ask a question in **Swan AI** to verify Qdrant retrieval, Gemini streaming, and Upstash Redis caching.

---

## 🛠️ Common Troubleshooting

- **PostgreSQL Connection Error:** Ensure PostgreSQL is running on `5432` (or check `?sslmode=require` for Prisma Postgres) and credentials/DB name match `others/.env`.
- **Resend OTP Error (`403` / Validation):** Confirm `RESEND_FROM_EMAIL=Swan Drive <onboarding@resend.dev>` and the recipient email matches your Resend account email.
- **Backblaze B2 Presigned URL Issues:** Verify your Application Key has read/write permissions for the bucket and `AWS_ENDPOINT_URL` starts with `https://`.
- **CORS Errors:** Make sure the frontend runs on `http://localhost:5173` or `http://127.0.0.1:5173`.
