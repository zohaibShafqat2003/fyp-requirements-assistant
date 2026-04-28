# Package Diagram (AIMARES)

This package diagram represents the major package-level dependencies in the AIMARES monorepo.

## Mermaid Package Diagram

```mermaid
flowchart LR
    %% =========================
    %% Monorepo Packages
    %% =========================

    subgraph FE[Presentation Layer]
        UI[apps/ui\nNext.js Frontend]
        CLIENT[packages/client\nAPI Client SDK]
        CONTRACTS[packages/contracts\nShared Contracts]
    end

    subgraph BE[Backend Application Layer - apps/api]
        ROUTERS[routers/*\nHTTP Endpoints]
        MAF[maf/*\nWorkflow + Runner + State]
        AF[af/*\nAgent Framework Runtime]
        DDA[dda/*\nDomain Detection]
        RAG[rag/*\nRetrieval + Index]
        VALIDATE[validate/*\nQuality + Gap Rules]
        COMPOSER[composer/*\nArtifact Composition]
        ORCH[orchestrator/*\nTrace + Manifest]
        INTEG[integrations/* + routers/stitch.py\nJira and Stitch Integration]
        DBPKG[db/*\nORM Models + Session]
        STORAGE[storage/*\nSupabase Storage Adapter]
        OBS[observability/*\nLogging + Metrics]
    end

    subgraph EXT[External Services]
        LLM[LLM Provider\nGemini/OpenAI]
        JIRA[Jira Cloud]
        STITCH[Stitch MCP]
        PG[(PostgreSQL / Supabase DB)]
        OBJ[(Supabase Object Storage)]
        FAISS[(FAISS Index Files)]
    end

    %% =========================
    %% Package Dependencies
    %% =========================

    UI --> CLIENT
    UI --> CONTRACTS
    CLIENT --> CONTRACTS
    CLIENT --> ROUTERS

    ROUTERS --> MAF
    ROUTERS --> INTEG
    ROUTERS --> DBPKG
    ROUTERS --> STORAGE
    ROUTERS --> OBS

    MAF --> DDA
    MAF --> RAG
    MAF --> AF
    MAF --> VALIDATE
    MAF --> COMPOSER
    MAF --> ORCH
    MAF --> DBPKG
    MAF --> STORAGE

    AF --> LLM
    RAG --> FAISS

    INTEG --> JIRA
    INTEG --> STITCH
    INTEG --> DBPKG
    INTEG --> STORAGE

    DBPKG --> PG
    STORAGE --> OBJ
    ORCH --> DBPKG
```

## Notes

- `packages/contracts` is the schema/type contract boundary shared by UI/client/backend.
- `packages/client` encapsulates API calls and keeps frontend route calls consistent.
- `maf/*` is the deterministic orchestration core and coordinates DDA, RAG, agents, validation, and composition.
- Integration paths are isolated under Jira/Stitch modules to keep external coupling controlled.
- Persistence is split into relational state (`db/*` -> PostgreSQL) and artifact blobs (`storage/*` -> object storage).
