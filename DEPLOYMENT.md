# Deployment Guide

> **AIMARES — AI-Assisted Multi-Agent Requirements Engineering System**

This document describes how to deploy the AIMARES system using:

- **Railway** → FastAPI backend + Orchestrator + RAG + Postgres
- **Vercel** → Next.js UI
- **Railway Volume or Supabase** → Artifact storage (stories, NFRs, bundles, exports)

This deployment layout matches your system architecture (L0–L6) and supports deterministic multi-agent workflows, SSE trace streaming, and Postgres persistence.

---

## 1. Deployment Architecture Overview

```
                ┌──────────────────────────┐
                │          Vercel          │
                │     Next.js Frontend     │
                │ (UI + SSE Trace Viewer)  │
                └───────────▲──────────────┘
                            │  HTTPS
                            ▼
          ┌─────────────────────────────────────┐
          │                Railway               │
          │    FastAPI API + L3 Orchestrator     │
          │  DDA, RAG, Validator, Composer       │
          └───────────┬──────────────┬──────────┘
                      │              │
                      ▼              ▼
            ┌────────────────┐   ┌────────────────┐
            │   Postgres     │   │  Object Store   │
            │ (sessions,     │   │ (Exports/ZIPs)  │
            │ stories, nfrs) │   │ Railway/Supabase│
            └────────────────┘   └────────────────┘
```

| Layer | Service | Platform |
|-------|---------|----------|
| L0 Frontend | Next.js UI | Vercel |
| L0 API Gateway | FastAPI | Railway |
| L1-L5 | Orchestrator, DDA, RAG, Validator, Composer | Railway |
| L6 Storage | PostgreSQL + Object Storage | Railway + Supabase |

---

## 2. Backend Deployment — Railway

The backend includes:

- FastAPI service (L0 API Gateway)
- L3 Deterministic Workflow Orchestrator
- L1 DDA subsystem
- L2 RAG subsystem (FAISS)
- L4 Validator
- L5 Composer
- SSE Trace Engine
- Postgres + optional object storage

### 2.1 Create Railway Project

1. Go to https://railway.app
2. Create a new project
3. Add:
   - **FastAPI Service** (from GitHub repo)
   - **PostgreSQL Database**
   - **Volume** or Supabase storage (optional but recommended)

### 2.2 Backend Folder Structure

```
apps/api/
├── main.py
├── routers/
├── models/          # SQLAlchemy models
├── orchestrator/    # L3 runner
├── dda/
├── rag/
├── validators/
├── composer/
├── storage/
├── config.py
└── requirements.txt
```

### 2.3 Environment Variables (Railway)

Add the following in Railway dashboard:

```bash
# Database
DATABASE_URL=postgresql://user:pass@host:5432/db

# Security
JWT_SECRET=your-secret-key

# Model Provider
MODEL_PROVIDER=gemini
GEMINI_API_KEY=your-gemini-key

# Paths
FAISS_PATH=/data/faiss/index.faiss
EXPORT_BASE_PATH=/data/exports

# Determinism
ORCHESTRATOR_SEED=42
LLM_TEMPERATURE=0.0
```

**If using Supabase for storage:**

```bash
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
```

### 2.4 Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Railway detects the Dockerfile automatically.

### 2.5 Running Alembic Migrations

After deployment, run migrations:

```bash
railway run alembic upgrade head
```

Or add to your start script:

```bash
# Production (Docker)
alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port 8000

# Local Development (Windows)
# .venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

### 2.6 SSE Support (Trace Streaming)

Railway fully supports Server-Sent Events.

**FastAPI endpoint (actual implementation):**

```python
from sse_starlette.sse import EventSourceResponse

@app.get("/trace/{session_id}/stream")
async def sse_trace(session_id: str):
    return EventSourceResponse(event_generator(session_id))
```

**Frontend listener:**

```javascript
const evt = new EventSource(`${API_URL}/trace/${sessionId}/stream`);
evt.addEventListener("trace", (e) => {
  const event = JSON.parse(e.data);
  // Update trace viewer with real agent events
});
```

### 2.7 Storage (Exports / ZIP Bundles)

#### Option A — Railway Volume (Simplest)

```
/data/exports/{session_id}/stories.md
/data/exports/{session_id}/srs.docx
/data/exports/{session_id}/bundle.zip
```

Mount a volume at `/data` in Railway settings.

#### Option B — Supabase Bucket (Production)

1. Create a bucket in Supabase Storage
2. Upload bundle files via API
3. Store public download URL in DB

```python
from supabase import create_client

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
supabase.storage.from_("exports").upload(path, file)
```

---

## 3. Frontend Deployment — Vercel

Next.js UI (L0 input & presentation layer) runs on Vercel.

### 3.1 Add Environment Variable

In Vercel dashboard → Settings → Environment Variables:

```
NEXT_PUBLIC_API_URL=https://your-backend.up.railway.app
```

This is how the UI connects to the Railway backend.

### 3.2 Build Settings

Default Vercel config works:

| Setting | Value |
|---------|-------|
| Framework | Next.js |
| Output | Automatic |
| Node Version | 18+ |
| Install Command | `pnpm install` |
| Build Command | `pnpm build` |

### 3.3 Deploy

**Via GitHub:**
1. Connect your repo to Vercel
2. Push to `main` branch
3. Auto-deploys

**Via CLI:**
```bash
vercel --prod
```

### 3.4 SSE Compatibility

Vercel supports SSE from external APIs. No special config needed.

```javascript
const evt = new EventSource(`${process.env.NEXT_PUBLIC_API_URL}/trace/${sessionId}/stream`);
```

---

## 4. Postgres Schema (Railway)

Tables from ARCHITECTURE.md:

| Table | Purpose |
|-------|---------|
| `sessions` | User sessions with brief |
| `runs` | Pipeline execution records |
| `stories` | Generated user stories |
| `nfrs` | Non-functional requirements |
| `apis` | API contracts |
| `trace_events` | Pipeline trace log |
| `quality_reports` | INVEST scores |
| `gap_reports` | Coverage analysis |

### Generate Migrations

```bash
# Initialize Alembic (first time)
alembic init alembic

# Auto-generate migration
alembic revision --autogenerate -m "init schema"

# Apply migration
alembic upgrade head
```

---

## 5. Authentication (JWT)

Backend signs JWT for demo user roles.

**Roles:** `admin`, `patient`, `doctor`, `clerk`

**Backend (FastAPI):**

```python
from jose import jwt

token = jwt.encode({"sub": user_id, "role": "admin"}, JWT_SECRET)
```

**Frontend (fetch with token):**

```javascript
fetch(url, {
  headers: { Authorization: `Bearer ${token}` }
})
```

> For FYP demo, simple JWT is sufficient. No advanced auth needed.

---

## 6. CORS Configuration

Ensure Railway backend allows Vercel origin:

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "https://your-app.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## 7. Health Checks

### Backend Health Endpoint

```python
@app.get("/health")
def health():
    return {"ok": True, "status": "healthy", "version": "1.0.0"}
```

### Railway Health Check

Set in Railway dashboard:
- **Health Check Path:** `/health`
- **Timeout:** 30s

---

## 8. Final Deployment Checklist

### Backend (Railway)

- [ ] FastAPI builds successfully
- [ ] FAISS index accessible (hospital RAG corpus loaded)
- [ ] Orchestrator L3 MVP can execute 2-agent pipeline
- [ ] Gemini API key configured (`GEMINI_API_KEY`)
- [ ] SSE trace works on real run (`/trace/{id}/stream`)
- [ ] DDA endpoints functional (`/dda/detect`, `/dda/prepare`, `/dda/ontology`)
- [ ] RAG endpoints functional (`/rag/search`, `/rag/glossary/{domain}`, `/rag/ready`)
- [ ] Download bundle endpoint returns links (`/download/{id}`)
- [ ] CORS allows Vercel origin

### Frontend (Vercel)

- [ ] `NEXT_PUBLIC_API_URL` points to Railway backend
- [ ] Brief submission works
- [ ] Live trace stream appears
- [ ] Results + download links display correctly

### System-Level

- [ ] Hospital brief generates real stories via Gemini
- [ ] DDA detects domain correctly (hospital/school/ecommerce)
- [ ] RAG search returns relevant context
- [ ] Trace events show real agent activity (not stubs)
- [ ] Response format uses `ok` envelope
- [ ] No extra keys in JSON output (RULES.md compliance)

---

## 9. Troubleshooting

| Issue | Solution |
|-------|----------|
| CORS errors | Add Vercel URL to `allow_origins` |
| SSE not working | Check Railway logs for connection drops |
| DB connection failed | Verify `DATABASE_URL` in Railway |
| FAISS not found | Ensure volume is mounted at `/data` |
| Migrations fail | Run `railway run alembic upgrade head` |
| Slow cold starts | Upgrade Railway plan or optimize imports |

---

## 10. Cost Estimates (Railway + Vercel)

| Service | Tier | Monthly Cost |
|---------|------|--------------|
| Railway (API + Postgres) | Hobby | ~$5-20 |
| Vercel (Frontend) | Free/Pro | $0-20 |
| Supabase (Storage) | Free | $0 |

Total for FYP demo: **~$5-20/month** (or free with trial credits)

---

## Quick Deploy Commands

```bash
# Backend (Railway)
railway login
railway link
railway up

# Frontend (Vercel)
vercel login
vercel --prod

# Run migrations
railway run alembic upgrade head
```

