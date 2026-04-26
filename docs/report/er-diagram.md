# ER Diagram (Database Design)

This ER diagram is based on the provided schema snapshot and is intended for report/design documentation.

## Mermaid ER Diagram

```mermaid
erDiagram
    SESSIONS ||--o{ RUNS : has
    SESSIONS ||--o{ STORIES : contains
    RUNS ||--o{ STORIES : generates

    SESSIONS ||--o{ APIS : tracks
    RUNS ||--o{ APIS : produces

    SESSIONS ||--o{ NFRS : tracks
    RUNS ||--o{ NFRS : produces

    SESSIONS ||--o{ ARTIFACTS : stores
    RUNS ||--o{ ARTIFACTS : emits

    SESSIONS ||--o{ QUALITY_REPORTS : logs
    RUNS ||--o{ QUALITY_REPORTS : evaluates

    SESSIONS ||--o{ GAP_REPORTS : logs
    RUNS ||--o{ GAP_REPORTS : evaluates

    SESSIONS ||--o{ RUN_CHECKPOINTS : checkpoints
    RUNS ||--o{ RUN_CHECKPOINTS : checkpoints

    SESSIONS ||--o{ TRACE_EVENTS : logs
    RUNS ||--o{ TRACE_EVENTS : logs

    RUNS ||--o{ AGENT_MESSAGES : has

    SESSIONS {
        varchar id PK
        text title
        text brief
        varchar domain_hint
        varchar status
        int seed
        float temp
        int version
        varchar af_session_id
        varchar af_thread_id
        varchar af_version
        timestamptz created_at
        timestamptz updated_at
    }

    RUNS {
        varchar id PK
        varchar session_id FK
        varchar status
        jsonb config_json
        varchar domain
        text summary
        jsonb stats_json
        int bundle_version
        varchar bundle_checksum
        varchar rules_version
        varchar glossary_version
        varchar index_version
        varchar prompts_hash
        varchar config_fingerprint
        varchar rag_manifest_hash
        timestamptz started_at
        timestamptz completed_at
        text error_message
        timestamptz created_at
        timestamptz updated_at
    }

    STORIES {
        varchar story_id PK
        varchar run_id FK
        varchar session_id FK
        varchar journey
        varchar persona
        text title
        text story
        text objective
        jsonb flow
        jsonb ac
        text_array tags
        text_array api_ids
        text_array nfr_ids
        varchar source_hash
        int version
        timestamptz deleted_at
        timestamptz created_at
        timestamptz updated_at
    }

    APIS {
        varchar api_id PK
        varchar session_id FK
        varchar run_id FK
        varchar method
        varchar path
        jsonb io_schema
        int version
        timestamptz deleted_at
        timestamptz created_at
        timestamptz updated_at
    }

    NFRS {
        varchar nfr_id PK
        varchar session_id FK
        varchar run_id FK
        varchar nfr_class
        text text
        jsonb sla
        int version
        timestamptz deleted_at
        timestamptz created_at
        timestamptz updated_at
    }

    ARTIFACTS {
        varchar id PK
        varchar run_id FK
        varchar session_id FK
        varchar kind
        text storage_key
        varchar content_type
        int bytes
        varchar sha256
        timestamptz created_at
    }

    QUALITY_REPORTS {
        int id PK
        varchar session_id FK
        varchar run_id FK
        jsonb averages
        jsonb per_story
        varchar rules_version
        timestamptz created_at
    }

    GAP_REPORTS {
        int id PK
        varchar session_id FK
        varchar run_id FK
        jsonb items
        jsonb coverage
        timestamptz created_at
    }

    RUN_CHECKPOINTS {
        varchar id PK
        varchar run_id FK
        varchar session_id FK
        varchar node_id
        int idx
        varchar state_hash
        varchar state_sha256
        jsonb state_json
        text af_checkpoint_id
        text af_state_sha256
        timestamptz created_at
    }

    TRACE_EVENTS {
        varchar id PK
        varchar run_id FK
        varchar session_id FK
        int idx
        timestamptz ts
        varchar agent
        varchar type
        jsonb data_json
        int turn
        varchar round_id
        jsonb tool_calls
        jsonb deltas
        jsonb params
        int latency_ms
        int tokens_in_est
        int tokens_out_est
        varchar agent_instance_id
        varchar node_id
        varchar parent_node_id
        varchar edge_type
    }

    AGENT_MESSAGES {
        varchar id PK
        varchar run_id FK
        text agent_name
        text role
        text content
        jsonb content_json
        text tool_name
        text tool_call_id
        int idx
        timestamptz created_at
    }

    ALEMBIC_VERSION {
        varchar version_num PK
    }
```

## Notes

- `STORIES` uses a composite primary key in the schema: `(story_id, run_id)`.
- `ARTIFACTS.session_id` is nullable but still linked to `SESSIONS` when available.
- `ALEMBIC_VERSION` is a migration metadata table and is intentionally isolated from domain relationships.
