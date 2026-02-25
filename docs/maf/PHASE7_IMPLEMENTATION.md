# Phase 7 — DB Truth: Threads + Checkpoints 🗄️

🎯 **Goal**: runs become **auditable + resumable + replayable** (DB is the source of truth)

---

## ✅ Step-by-step implementation plan

### 0) 🔧 Preconditions (don’t skip)

📌 Confirm you already have:

- ✅ `run_id` (UUID) used everywhere
- ✅ `trace_events` table (you’re already inserting `guard_decision`)
- ✅ a Pydantic `RunState` + canonical JSON function (from Phase 2)

💡 If you don’t have canonical JSON yet, implement it first because checkpoints rely on stable hashing.

---

## 1) 📊 DB Design (tables + indexes)

### 1.1 ✅ `agent_messages` (threads)

**Purpose**: store each agent’s message history (**audit + resume context**)

📌 Recommended columns:

- ✅ `id` (PK, UUID)
- ✅ `run_id` (FK/index)
- ✅ `agent_name` (e.g., `"SystemAnalystAgent"`)
- ✅ `role` (`system|user|assistant|tool`)
- ✅ `content` (text) OR `content_json` (jsonb)
- ✅ `tool_name` (nullable)
- ✅ `tool_call_id` (nullable)
- ✅ `idx` (monotonic per `run_id + agent_name`) ← **important for deterministic replay**
- ✅ `created_at` (server timestamp)

✅ Indexes:

- (`run_id`, `agent_name`, `idx`) **unique**
- (`run_id`, `created_at`) for audit queries

⚠️ Tip: Keep `content_json` for tool payload summaries and structured messages, and `content` for normal text.

---

### 1.2 ✅ `run_checkpoints`

**Purpose**: save state after each workflow node, so you can resume.

📌 Recommended columns:

- ✅ `id` (PK, UUID)
- ✅ `run_id` (FK/index)
- ✅ `node_id` or `step_name` (string) (e.g., `"Validate"`, `"Compose"`)
- ✅ `state_json` (jsonb)
- ✅ `state_sha256` (text, 64 chars)
- ✅ `idx` (monotonic per run) ← makes “latest checkpoint” deterministic
- ✅ `created_at` (server timestamp)

✅ Indexes:

- (`run_id`, `idx`) **unique**
- (`run_id`, `created_at`)
- (`run_id`, `node_id`) (optional)

---

## 2) ✅ Alembic migrations (DDL)

### 2.1 📌 Create migration

✅ Command:

```bash
alembic revision -m "add agent_messages and run_checkpoints"
```

### 2.2 🧱 Migration content (example)

```python
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


def upgrade():
    op.create_table(
        "agent_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_name", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("content_json", postgresql.JSONB(), nullable=True),
        sa.Column("tool_name", sa.Text(), nullable=True),
        sa.Column("tool_call_id", sa.Text(), nullable=True),
        sa.Column("idx", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_agent_messages_run_created",
        "agent_messages",
        ["run_id", "created_at"],
    )
    op.create_index(
        "ix_agent_messages_run_agent",
        "agent_messages",
        ["run_id", "agent_name"],
    )
    op.create_unique_constraint(
        "uq_agent_messages_run_agent_idx",
        "agent_messages",
        ["run_id", "agent_name", "idx"],
    )

    op.create_table(
        "run_checkpoints",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("node_id", sa.Text(), nullable=False),
        sa.Column("state_json", postgresql.JSONB(), nullable=False),
        sa.Column("state_sha256", sa.Text(), nullable=False),
        sa.Column("idx", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_run_checkpoints_run_created",
        "run_checkpoints",
        ["run_id", "created_at"],
    )
    op.create_unique_constraint(
        "uq_run_checkpoints_run_idx",
        "run_checkpoints",
        ["run_id", "idx"],
    )


def downgrade():
    op.drop_table("run_checkpoints")
    op.drop_table("agent_messages")
```

✅ Apply:

```bash
alembic upgrade head
```

---

## 3) 🧠 Implement `state/checkpoints.py`

🎯 Goal: save + load checkpoints deterministically

### 3.1 ✅ Canonical JSON + sha256

📌 Rules:

- ✅ sort keys
- ✅ stable lists (you already enforce stable ordering)
- ✅ exclude volatile fields (timestamps) or set them to `null` before hashing

Example:

```python
import json
import hashlib
from typing import Any


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()
```

### 3.2 ✅ Save checkpoint

```python
import json
from uuid import uuid4
from sqlalchemy.orm import Session
from typing import Dict


def save_checkpoint(db: Session, run_id, node_id: str, state_dict: Dict, idx: int):
    canon = canonical_json(state_dict)
    digest = sha256_hex(canon)

    db.execute(
        """
        INSERT INTO run_checkpoints (id, run_id, node_id, state_json, state_sha256, idx)
        VALUES (:id, :run_id, :node_id, :state_json::jsonb, :sha, :idx)
        """,
        {
            "id": str(uuid4()),
            "run_id": str(run_id),
            "node_id": node_id,
            "state_json": json.dumps(state_dict, ensure_ascii=False),
            "sha": digest,
            "idx": idx,
        },
    )
```

### 3.3 ✅ Load latest checkpoint

```python
from sqlalchemy.orm import Session


def load_latest_checkpoint(db: Session, run_id):
    row = db.execute(
        """
        SELECT node_id, state_json, state_sha256, idx, created_at
        FROM run_checkpoints
        WHERE run_id = :run_id
        ORDER BY idx DESC
        LIMIT 1
        """,
        {"run_id": str(run_id)},
    ).mappings().first()
    return row
```

---

## 4) 💬 Implement `state/threads.py`

🎯 Goal: append + read per-agent thread safely

### 4.1 ✅ Append message (monotonic idx)

```python
import json
from uuid import uuid4
from sqlalchemy.orm import Session


def next_agent_idx(db: Session, run_id, agent_name: str) -> int:
    row = db.execute(
        """
        SELECT COALESCE(MAX(idx), -1) AS m
        FROM agent_messages
        WHERE run_id = :run_id AND agent_name = :agent
        """,
        {"run_id": str(run_id), "agent": agent_name},
    ).mappings().first()
    return int(row["m"]) + 1


def append_message(
    db: Session,
    run_id,
    agent_name: str,
    role: str,
    content: str | None = None,
    content_json=None,
    tool_name=None,
    tool_call_id=None,
):
    idx = next_agent_idx(db, run_id, agent_name)
    db.execute(
        """
        INSERT INTO agent_messages (
            id, run_id, agent_name, role, content, content_json, tool_name, tool_call_id, idx
        )
        VALUES (
            :id, :run_id, :agent, :role, :content, :content_json::jsonb, :tool_name, :tool_call_id, :idx
        )
        """,
        {
            "id": str(uuid4()),
            "run_id": str(run_id),
            "agent": agent_name,
            "role": role,
            "content": content,
            "content_json": json.dumps(content_json, ensure_ascii=False)
            if content_json is not None
            else None,
            "tool_name": tool_name,
            "tool_call_id": tool_call_id,
            "idx": idx,
        },
    )
```

### 4.2 ✅ Load thread for resume

```python
from sqlalchemy.orm import Session


def load_thread(db: Session, run_id, agent_name: str):
    rows = db.execute(
        """
        SELECT role, content, content_json, tool_name, tool_call_id, idx, created_at
        FROM agent_messages
        WHERE run_id = :run_id AND agent_name = :agent
        ORDER BY idx ASC
        """,
        {"run_id": str(run_id), "agent": agent_name},
    ).mappings().all()
    return list(rows)
```

---

## 5) 🧩 Wire into workflow runner (resume + checkpoint per node)

### 5.1 ✅ Decide “node order map”

📌 You need a deterministic function:

- `node_id -> checkpoint_idx`
- and a function to get “next node after last checkpoint”

Example:

- `DDA_Prepare = 0`
- `RAG_Search = 1`
- `System_Analyze = 2`
- …
- `Compose = N`

### 5.2 ✅ Run strategy (core logic)

✅ At run start:

- 🔍 check `run_checkpoints` latest
- if exists → load `RunState` from `state_json`
- restore agent threads into agent objects (if you keep an in-memory thread mirror)

✅ During each node:

- emit trace: `step_started`
- run node function
- emit trace: `step_completed`
- ✅ `save_checkpoint(run_id, node_id, state_dict, idx)`
- commit DB

⚠️ If node fails:

- emit trace: `step_failed`
- keep last checkpoint intact
- retry can resume safely

---

## 6) 🔁 Resume behavior (what “resume” means)

### 6.1 ✅ Minimal resume (required for Phase 7)

- ✅ Load latest checkpoint state
- ✅ Continue from next node
- ✅ Threads loaded for audit (even if you don’t inject them back yet)

### 6.2 💡 Full resume (recommended)

✅ Threads are used to rehydrate agent memory:

- For each agent call: pass loaded thread as conversation context
- Append new messages as you go

📌 This matches your “context keeping” requirement.

---

## 7) ✅ Tests (must-have)

### 7.1 🧪 Checkpoint creation test

✅ Run workflow once, verify:

- `run_checkpoints` count == number of executed nodes
- `idx` increments strictly
- `state_sha256` matches recomputed hash

### 7.2 🧪 Resume test (crash simulation)

✅ Scenario:

- run until node `"LeadDev_Plan"`
- kill process (or raise exception)
- rerun same `run_id`

Expect:

- it resumes from `"Validate"` (next node)
- it does NOT duplicate old checkpoints (`idx` continues, or you detect and skip)

📌 Recommended rule:

- if checkpoint for (`run_id`, `node_id`) already exists and `state_sha256` matches → skip insert (**idempotency**)

### 7.3 🧪 Thread audit test

- append 3 messages for agent
- load thread and confirm order by `idx`

---

## 8) ✅ Exit criteria checklist (Phase 7 done)

✅ You can claim Phase 7 complete when:

- ✅ `agent_messages` table exists + populated per run
- ✅ `run_checkpoints` table exists + one checkpoint after every node
- ✅ You can hard-stop mid-run and resume from last checkpoint
- ✅ Replay is possible: load checkpoint state and re-compose bundle without re-running earlier nodes
  (even if you implement that fully in Phase 10)
