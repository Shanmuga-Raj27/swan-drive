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