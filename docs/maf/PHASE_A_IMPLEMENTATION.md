# Phase A — AF Install + Skeleton Adapter (Implemented)

**Scope**: Adds Microsoft Agentic Framework (**AF**) behind an isolated adapter boundary, plus a smoke endpoint and manifest provenance.

**Locked constraints (must remain true)**

- `workflow.py` remains the outer workflow authority.
- AF runs inside nodes only (later phases); Phase A is isolated.
- DB tables remain the source of truth.
- Bundle pipeline remains canonical (`manifest.json`, `checksums.txt`, `bundle.zip`).
- Naming: project orchestrator is **MAF**, Microsoft framework is **AF**.

---

## What changed (Phase A)

### 1) Dependency + version pin

Pinned in apps/api/requirements.txt:

- `agent-framework==1.0.0b260212`
- `agent-framework-core==1.0.0b260212`

### 2) AF boundary module

Created the AF adapter boundary at apps/api/af/:

- __init__.py
- config.py (minimal env-driven settings)
- runtime.py (adapter facade; deterministic stub for Phase A)
- session.py (placeholder session/thread contract)
- middleware/, tools/, agents/, checkpoints/ (placeholders)

### 3) AF smoke endpoint

Added:

- apps/api/routers/af.py
- Mounted in apps/api/main.py at prefix `/af`

Endpoint:

- `GET /af/smoke`

Expected response shape:

- `ok: true`
- `agent_framework_version` (metadata; fallback `"unknown"`)
- `agent_response: "agent ok"`
- `tools_registered: []`
- `middleware_registered: []`

### 4) Manifest provenance

Updated apps/api/orchestrator/bundle_manifest.py to include:

- `agent_framework_version`

Implementation notes:

- Uses `importlib.metadata.version()`.
- Prefers `agent-framework`, falls back to `agent-framework-core`, else `"unknown"`.

---

## Verification

### Run server

From repo root:

- `uvicorn apps.api.main:app --reload`

### Smoke check

- `curl http://127.0.0.1:8000/af/smoke`

### Regression check

- `/maf/*` behavior and outputs remain unchanged.

---

## Implementation location

A more “code-adjacent” copy also exists at:

- apps/api/af/docs/PHASE_A_IMPLEMENTATION.md
