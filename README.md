<div align="center">

<img src="project-images/swan_logo_final_clean.svg" alt="Swan Drive Logo" width="130" />

# Swan Drive

> **Swan Drive is an intelligent document workspace for everyone.**  
> **Cloud Document Storage with AI-powered document search.**  
> **Ask questions and understand your documents with Swan AI.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-swandrive.me-FF6B00?style=for-the-badge&logo=vercel&logoColor=white)](https://swandrive.me)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React 19](https://img.shields.io/badge/React%2019-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev)
[![Material UI](https://img.shields.io/badge/MUI%209-007FFF?style=for-the-badge&logo=mui&logoColor=white)](https://mui.com)
[![Qdrant](https://img.shields.io/badge/Qdrant-Vector%20Search-DC2626?style=for-the-badge)](https://qdrant.tech)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL%20v3-blue.svg?style=for-the-badge)](LICENSE)

---

**🌐 Live Application:** [https://swandrive.me](https://swandrive.me)  
**📬 Developer Contact:** [Email](mailto:rshanmugaraj11@gmail.com) · [LinkedIn](https://www.linkedin.com/in/shanmugaraj27)

</div>

> `NOTE:`
> **Live Demo Backend Schedule:**  
> The frontend client is hosted 24/7 on **Vercel Edge CDN**. Due to AWS free-tier credit limits, the backend compute instance on **AWS EC2** is active daily from **9:30 AM to 4:00 PM IST (`Asia/Kolkata`)**.  
> If you visit outside these operational hours and find the backend paused, feel free to reach out directly via [Email](mailto:rshanmugaraj11@gmail.com) or [LinkedIn](https://www.linkedin.com/in/shanmugaraj27) to spin it up or schedule a live walkthrough!

---

## ✨ Key Features

- **Direct Cloud Storage:** Upload multi-format files (PDF, DOCX, XLSX, CSV, Markdown, TXT) up to 50 MB directly to AWS S3 Storage via presigned URLs without server bottlenecks.
- **Semantic Document Search:** Search documents by natural language meaning across titles, tags, and descriptions using dense vector embeddings, with automatic SQL keyword fallback.
- **Swan AI Grounded Q&A:** Select up to 5 indexed documents and receive token-by-token streamed answers via Server-Sent Events (SSE) with verifiable source citations.
- **Corpus-Revisioned Caching:** Serve repeat queries instantly through a fail-open Redis Cache whose keys automatically invalidate whenever documents are re-indexed.
- **Modern MUI Interface:** Responsive React 19 and Material UI (MUI 9) single-page workspace featuring light/dark themes and live backend health indicators.
- **OTP & Multi-Tenant Security:** Protected by Argon2id password hashing, short-lived JWTs, Resend email OTP verification via atomic Redis checks, login rate limiting, and strict tenant isolation.

---

## 🛠️ Tech Stack

| Layer | Technologies & Libraries | Key Responsibilities |
| :--- | :--- | :--- |
| **Frontend** | **React 19**, **Vite**, **Material UI (MUI 9)**, **Axios** | Single-page app (SPA), custom MUI design tokens, JWT interceptors, and Server-Sent Events (SSE) streaming consumer. |
| **Backend** | **Python 3.12**, **FastAPI**, **Uvicorn / Gunicorn**, **Pydantic** | High-performance asynchronous REST API, request schema validation, streaming endpoints, and background task workers. |
| **Auth & Email** | **Resend API**, **Argon2id (`pwdlib`)**, **JWT (`python-jose`)** | Transactional OTP email delivery via Resend REST API; Argon2id password hashing and JWT bearer token issuance. |
| **AI / RAG & Vectors** | **Google GenAI SDK**, **Gemini API**, **Qdrant Cloud**, **PyMuPDF** | Vector embeddings via `gemini-embedding-2` (768d Cosine), streaming generation via Gemini multi-model fallback (`gemini-3.1-flash-lite`), and PDF parsing. |
| **Database & Cache** | **AWS RDS MySQL 8.0**, **SQLAlchemy 2**, **Alembic**, **Upstash Redis** | Relational user/file metadata and chunk staging with connection pooling; serverless REST-based fail-open query caching (24h TTL), ephemeral OTP staging (10m TTL), and login rate limiting. |
| **Cloud & DevOps** | **AWS EC2 (`t3.micro`)**, **AWS S3**, **Vercel Edge**, **Docker & Compose**, **Nginx** | Containerized backend deployment behind Nginx reverse proxy, client-direct S3 presigned transfers, and Vercel edge reverse-proxy rewrites. |

---

## 🧠 Swan AI RAG Architecture & Pattern

**RAG Architecture & Pattern:** **Advanced RAG — Eager Versioned Indexing + Two-Stage Retrieve-and-Hydrate with Fail-Open Corpus-Revisioned Caching**

```mermaid
flowchart TD
    subgraph Ingestion["Async Ingestion & Versioned Indexing"]
        direction TB
        S3["AWS S3 Storage"] -->|"1. Bounded Read"| Extract["Text Extraction & Cleaning"]
        Extract -->|"2. Sliding-Window Chunks"| Stage["Chunk Staging"]
        Stage -->|"Store Source Text"| MySQL_I["MySQL DB"]
        Stage -->|"3. Embed Chunks"| Embed_I["Gemini AI Embeddings"]
        Embed_I -->|"4. Upsert Vector Pointers"| Qdrant_I["Qdrant Vector DB"]
        Qdrant_I -->|"5. Verify & Cut Over Version"| MySQL_I
    end

    subgraph Query["Online Query & Grounded Generation"]
        direction TB
        Req["User Question"] -->|"1. Validate Scope"| API["FastAPI Backend"]
        API -->|"2. Check Revisioned Key"| Redis["Redis Cache"]
        Redis -->|Hit| UI["React UI"]
        Redis -->|Miss| Embed_Q["Gemini AI Embeddings"]
        Embed_Q -->|"3. Tenant-Filtered Search"| Qdrant_Q["Qdrant Vector DB"]
        Qdrant_Q -->|"4. Hydrate Active Text"| MySQL_Q["MySQL DB"]
        MySQL_Q -->|"5. Dedupe, Cap & Budget"| Filter["Context Filter & Guard"]
        Filter -->|No Evidence| Abstain["Safe Abstention"]
        Abstain --> UI
        Filter -->|"6. Grounded Stream"| Gen["Gemini AI Generation"]
        Gen -->|"7. Verify Citations"| Cite["Citation Validator"]
        Cite -->|"Cache Answer"| Redis
        Cite -->|"Stream & Sources"| UI
    end
```

- **Eager Versioned Indexing:** Documents are parsed across formats, split into 800-word overlapping chunks, staged in MySQL DB, and embedded into Qdrant Vector DB with an atomic version cutover so queries never hit partial indexes.
- **Two-Stage Retrieve-and-Hydrate:** Qdrant Vector DB stores lightweight vector pointers only, while MySQL DB serves as the source of truth—hydrating verified text in rank order before deduplicating, capping per-file hits, and enforcing a token budget.
- **Fail-Open Caching & Grounded Guardrails:** Corpus-revisioned Redis Cache keys invalidate automatically on re-indexing; uncached queries abstain when evidence is insufficient, stream via multi-model Gemini AI fallback, and strip invalid citations post-generation.

---

## 🏛️ Swan Drive High-Level Architecture

```mermaid
flowchart TD
    User["User"] --> Edge["Vercel Edge CDN & React UI"]
    Edge -->|"Direct Presigned Upload / View"| S3["AWS S3 Storage"]
    Edge -->|"HTTPS API & SSE Stream"| EC2

    subgraph EC2["AWS EC2 Cloud"]
        direction TB
        Nginx["Nginx Reverse Proxy"] --> API["FastAPI Backend"]
    end

    API -->|"Users, Metadata & Chunks"| MySQL["MySQL DB"]
    API -->|"Read Document Bytes"| S3
    API -->|"Vector Search & Upserts"| Qdrant["Qdrant Vector DB"]
    API -->|"Cache, OTP & Rate Limits"| Redis["Redis Cache"]
    API -->|"Embeddings & Generation"| Gemini["Gemini AI"]
    API -->|"Verification OTPs"| Resend["Resend Email"]
```

- **Edge-to-Cloud Compute:** The React UI runs globally on Vercel Edge CDN, routing API and SSE streaming calls to a containerized FastAPI Backend behind Nginx on AWS EC2 Cloud while sending file binaries directly to AWS S3 Storage.
- **Decoupled Relational & Vector Stores:** MySQL DB manages users, file metadata, and staged document chunks, paired with Qdrant Vector DB for tenant-isolated 768-dimensional cosine similarity search.
- **Managed AI, Caching & Messaging:** Gemini AI handles embeddings and streaming generation, Redis Cache provides fail-open answer caching, OTP staging, and login rate limiting, and Resend Email delivers verification codes.

---

## 🤝 Open Source & Contributing

Contributions, feedback, and suggestions are warmly welcomed! Whether you're fixing a bug, proposing a new feature, improving documentation, or optimizing RAG retrieval:

1. **Fork** the repository
2. **Create** your feature branch (`git checkout -b feature/amazing-feature`)
3. **Commit** your changes (`git commit -m 'Add some amazing feature'`)
4. **Push** to the branch (`git push origin feature/amazing-feature`)
5. **Open** a Pull Request

Feel free to open an Issue to report bugs or discuss roadmap ideas.

---

## 📄 License

This project is open-source software licensed under the [GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE).
