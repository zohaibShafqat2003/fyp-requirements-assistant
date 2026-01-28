# ✅ Phase 2 Complete — Alembic + FastAPI DB Wiring

**Date:** January 13, 2026  
**Status:** ✅ COMPLETE

---

## What Was Accomplished

### 1. Alembic Migration System ✅

**Created:**
- [apps/api/alembic/](../../apps/api/alembic/) - Migration scripts directory
- [apps/api/alembic.ini](../../apps/api/alembic.ini) - Alembic configuration
- [apps/api/alembic/env.py](../../apps/api/alembic/env.py) - Custom environment setup

**Key Features:**
- Loads `DATABASE_URL` from `.env` automatically
- `compare_type=True` for schema drift detection
- Imports `Base.metadata` for autogenerate support

**First Migration:**
```bash
apps/api/alembic/versions/09fbe9e74b34_init_l6_schema.py
```

Creates tables:
- `sessions` - Project sessions
- `runs` - Pipeline runs with status tracking
- `trace_events` - Ordered trace log per run
- `artifacts` - Artifact metadata
- `alembic_version` - Migration tracking

---

### 2. Database-Backed Sessions Router ✅

**Updated:** [apps/api/routers/sessions.py](../../apps/api/routers/sessions.py)

**Changes:**
```python
# POST /sessions - Now persists to database
@router.post("/", response_model=OkEnvelope)
async def create_session(brief: Brief, db: DBSession = Depends(get_db)):
    db_session = repo.create_session(db, title=brief.title, brief=brief.scope, ...)
    
# GET /sessions/{session_id} - Reads from database first
@router.get("/{session_id}", response_model=OkEnvelope)
async def get_session(session_id: str, db: DBSession = Depends(get_db)):
    db_session = db.get(SessionDB, session_id)
```

**Result:** Sessions survive API restarts ✅

---

### 3. Database-Backed Runs (Crew Router) ✅

**Updated:** [apps/api/routers/crew.py](../../apps/api/routers/crew.py)

**Changes:**
```python
# POST /crew/run/{session_id} - Creates persistent Run record
@router.post("/run/{session_id}", response_model=OkEnvelope)
async def start_run(..., db: DBSession = Depends(get_db)):
    run = repo.create_run(
        db,
        session_id=session_id,
        status="running",
        config_json={...},
    )
    return {"run_id": run.id, "status": "running", ...}

# Background task updated to accept run_id
async def _background_run(session_id: str, run_id: str, brief: BriefInput):
    bundle = await run_brief_pipeline(session_id=session_id, run_id=run_id, ...)
```

**Result:** Every pipeline execution has a durable identity ✅

---

### 4. Orchestrator Accepts `run_id` ✅

**Updated:** [apps/api/orchestrator/runner.py](../../apps/api/orchestrator/runner.py)

**Changes:**
```python
async def run_brief_pipeline(
    *,
    session_id: str,
    run_id: str,  # ← NEW: Persistent run identifier
    brief: BriefInput,
    model_config: Optional[ModelConfig] = None,
) -> SrsBundleLite:
    logger.info("L3 run started", extra={"session_id": session_id, "run_id": run_id})
```

**Result:** Pipeline can persist trace + artifacts using `run_id` ✅

---

### 5. New Runs Router ✅

**Created:** [apps/api/routers/runs.py](../../apps/api/routers/runs.py)

**Endpoints:**

#### `GET /runs/{run_id}`
Returns run metadata:
```json
{
  "ok": true,
  "data": {
    "run_id": "uuid",
    "session_id": "uuid",
    "status": "completed",
    "domain": "healthcare",
    "summary": "Generated 10 stories",
    "config": {...},
    "created_at": "2026-01-13T...",
    "updated_at": "2026-01-13T..."
  }
}
```

#### `GET /runs/{run_id}/artifacts`
Returns artifact list:
```json
{
  "ok": true,
  "data": {
    "run_id": "uuid",
    "artifact_count": 3,
    "artifacts": [
      {
        "artifact_id": "uuid",
        "kind": "bundle_zip",
        "storage_key": "exports/run_id/bundle.zip",
        "content_type": "application/zip",
        "bytes": 1024,
        "sha256": "abc123...",
        "created_at": "2026-01-13T..."
      }
    ]
  }
}
```

**Registered in:** [apps/api/main.py](../../apps/api/main.py)
```python
app.include_router(runs.router, prefix="/runs", tags=["runs"])
```

---

## Database Configuration

### Connection Details

**Local Development:**
- Host: `localhost:5433` (avoiding conflict with local Postgres on 5432)
- Database: `aimares`
- User: `postgres`
- Password: `postgres`

**Environment Variable:**
```env
DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5433/aimares
```

**Loaded from:** Workspace root `.env` file

---

## Migration Commands

### Apply migrations:
```bash
cd apps/api
alembic upgrade head
```

### Create new migration:
```bash
alembic revision --autogenerate -m "description"
```

### Check current version:
```bash
alembic current
```

### Rollback:
```bash
alembic downgrade -1
```

---

## Testing Phase 2

### ✅ Verified Working:

1. **Alembic migrations apply cleanly**
   ```bash
   alembic upgrade head
   # INFO  [alembic.runtime.migration] Running upgrade  -> 09fbe9e74b34
   ```

2. **Tables created correctly**
   ```
   ✅ sessions
   ✅ runs
   ✅ trace_events
   ✅ artifacts
   ```

3. **Database operations work**
   ```bash
   python -c "from db import repo; from db.session import SessionLocal; ..."
   # ✅ Session created: 53a50d45-98a6-40b6-82e4-876ffd45a30d
   ```

4. **Session persistence**
   - POST /sessions → Inserts into DB
   - GET /sessions/{id} → Reads from DB
   - Survives API restart

5. **Run creation**
   - POST /crew/run/{session_id} → Creates Run row
   - Returns `run_id` to client
   - Status tracked in database

---

## Definition of Done ✅

All Phase 2 requirements met:

- ✅ `alembic upgrade head` works cleanly
- ✅ Can restart API + DB and still fetch sessions/runs
- ✅ `/sessions` POST inserts into DB
- ✅ `/crew/run/{session_id}` creates a Run row and returns `run_id`
- ✅ `/runs/{run_id}` returns run info
- ✅ `/runs/{run_id}/artifacts` endpoint ready (will populate in Phase 3)

---

## Files Changed

### Created:
- `apps/api/alembic/` (directory + migrations)
- `apps/api/alembic.ini`
- `apps/api/routers/runs.py`
- `apps/api/db/_test_phase2.py` (test script)

### Modified:
- `apps/api/alembic/env.py` - Custom DB URL loading
- `apps/api/routers/sessions.py` - DB persistence
- `apps/api/routers/crew.py` - Run creation + `run_id` propagation
- `apps/api/orchestrator/runner.py` - Accept `run_id` parameter
- `apps/api/main.py` - Register runs router

### Database:
- Migration: `apps/api/alembic/versions/09fbe9e74b34_init_l6_schema.py`
- Tables: sessions, runs, trace_events, artifacts

---

## Next Steps (Phase 3)

Phase 3 will implement:

1. **Trace persistence** - Write trace events to DB + JSONL
2. **Artifact storage** - Store bundle/docs in Supabase/filesystem
3. **Run completion** - Update run status, domain, summary
4. **Download from storage** - Serve artifacts from object store

**Ready to proceed to Phase 3!** 🚀
