# 🚀 Sprint Deployment Guide — AIMARES Staging Deployment

## Sprint Goal 🎯

Deploy AIMARES safely to a staging environment using:

```text
Backend  → Railway
Frontend → Vercel
Database → Supabase Postgres
Storage  → Supabase Storage
Branch   → deploy/staging
```

Your repo-specific deployment guide already defines this architecture: Railway for FastAPI backend, Vercel for Next.js frontend, and Supabase/Railway storage for persistence and artifacts. 

---

# ✅ Sprint Status Summary

## Already Done

* ✅ Created `deploy/staging` branch.
* ✅ Pushed `deploy/staging` to GitHub.
* ✅ Fixed `requirements.txt`.
* ✅ Added `python-docx==1.1.2`.
* ✅ Added `reportlab==4.2.5`.
* ✅ Fixed `pywin32` for Railway/Linux using:

```txt
pywin32==311; sys_platform == "win32"
```

* ✅ `pip install -r requirements.txt` passed locally.
* ✅ Fixed Dockerfile to use Railway `$PORT`.
* ✅ Dockerfile now uses `requirements.txt`, not `requirements-lock.txt`. GitHub confirms the staging Dockerfile installs `requirements.txt` and starts Uvicorn with `${PORT:-8000}` after Alembic migration. 
* ✅ Added CORS support for `FRONTEND_ORIGIN`.
* ✅ `main.py` syntax check passed with:

```powershell
python -m py_compile main.py
```

* ✅ GitHub staging branch now contains the CORS logic using `FRONTEND_ORIGIN`. 
* ✅ UI API base route helper improved to avoid broken slash handling.
* ✅ `deploy/staging` is ahead of `main` and ready for staging deployment.

---

# Sprint Phase 0 — Safety and Branch Setup

## Status: ✅ Done

### Completed

```powershell
git switch -c deploy/staging
git add apps/api/requirements.txt apps/api/Dockerfile apps/api/alembic.ini apps/ui/src/lib/api/routes.ts
git commit -m "Prepare backend and UI for staging deployment"
git push -u origin deploy/staging
```

### Current result

```text
deploy/staging → pushed to GitHub
```

---

# Sprint Phase 1 — Backend Deployment Preparation

## Status: ✅ Mostly Done

## 1.1 Requirements file

### Status: ✅ Done

Your `requirements.txt` is now the deployment dependency file.

Confirmed locally:

```powershell
python -m pip install -r requirements.txt
```

Important packages confirmed:

```txt
python-docx==1.1.2
reportlab==4.2.5
pywin32==311; sys_platform == "win32"
```

## 1.2 Dockerfile

### Status: ✅ Done

Your Dockerfile should now be:

```dockerfile
FROM python:3.10-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt

RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
```

GitHub staging currently confirms this setup. 

## 1.3 CORS

### Status: ✅ Done

Your backend now allows:

```text
http://localhost:3000
```

and also:

```text
FRONTEND_ORIGIN
```

Your current staging `main.py` includes:

```python
allow_origins=[
    origin
    for origin in [
        "http://localhost:3000",
        os.getenv("FRONTEND_ORIGIN", "").strip(),
    ]
    if origin
]
```

This is correct for Railway + Vercel. 

## 1.4 Alembic DB URL safety

### Status: ⚠️ Verify Once Before Railway

Run this from project root:

```powershell
Select-String -Path apps/api/alembic.ini -Pattern "postgresql://"
```

✅ Safe result:

```ini
sqlalchemy.url = postgresql://CHANGE_ME
```

❌ Unsafe result:

```ini
sqlalchemy.url = postgresql://real-user:real-password@...
```

If unsafe, replace it with:

```ini
sqlalchemy.url = postgresql://CHANGE_ME
```

Then commit:

```powershell
git add apps/api/alembic.ini
git commit -m "Remove committed database URL from Alembic config"
git push
```

---

# Sprint Phase 2 — Final Local Verification

## Status: ⏳ Next

Run these before Railway deployment.

## 2.1 Check Git status

```powershell
git status
```

Expected:

```text
On branch deploy/staging
Your branch is up to date with 'origin/deploy/staging'.
nothing to commit, working tree clean
```

If not clean, commit or restore changes before deployment.

## 2.2 Check Dockerfile

From project root:

```powershell
Select-String -Path apps/api/Dockerfile -Pattern "requirements","PORT","alembic"
```

Expected:

```text
COPY requirements.txt ./requirements.txt
pip install --no-cache-dir -r requirements.txt
alembic upgrade head
--port ${PORT:-8000}
```

## 2.3 Check backend syntax

```powershell
cd apps/api
python -m py_compile main.py
cd ../..
```

Status: ✅ Already passed once.

## 2.4 Run backend locally

```powershell
cd apps/api
python -m uvicorn main:app --reload --port 8000
```

In another terminal:

```powershell
curl http://localhost:8000/health
curl http://localhost:8000/ready
curl http://localhost:8000/rag/ready
```

Expected minimum:

```json
{"ok": true, "status": "healthy"}
```

---

# Sprint Phase 3 — Supabase Setup

## Status: ⏳ Pending

## 3.1 Rotate DB password

### Status: ⚠️ Important

Because a database URL was previously found in `alembic.ini`, rotate/reset the Supabase database password before production-style deployment.

Steps:

1. Open Supabase project.
2. Go to database settings.
3. Reset database password.
4. Copy the new pooler connection string.
5. Use it only in Railway env as `DATABASE_URL`.

## 3.2 Create storage bucket

Create private bucket:

```text
exports
```

Recommended settings:

```text
Bucket name: exports
Visibility: private
Signed URLs: enabled through backend
```

---

# Sprint Phase 4 — Railway Backend Deployment

## Status: ⏳ Pending

## 4.1 Create Railway backend service

In Railway:

```text
New Project → Deploy from GitHub
```

Select:

```text
zohaibShafqat2003/fyp-requirements-assistant
```

Branch:

```text
deploy/staging
```

Root directory:

```text
apps/api
```

Railway should detect:

```text
apps/api/Dockerfile
```

Health check path:

```text
/health
```

## 4.2 Railway environment variables

Add these:

```env
ENVIRONMENT=staging
PYTHONUNBUFFERED=1

DATABASE_URL=your_supabase_pooler_database_url

GEMINI_API_KEY=your_gemini_key
GEMINI_MODEL_ID=gemini-2.5-flash-lite
MODEL_PROVIDER=gemini

USE_MAF=1
AF_ENABLED=1
AF_TOOLS_ENABLED=1
AF_AGENTS_MODE=active
AF_MODEL_PROVIDER=gemini
AF_MODEL_ID=gemini-2.5-flash-lite
AF_STRICT_JSON=1
AF_SESSION_ENABLED=1
AF_MIDDLEWARE_ENABLED=1
AF_STRICT_ALLOWLIST=1
AF_MAX_PARSE_RETRIES=2
AF_FAIL_ON_SCHEMA_ERROR=1

REPLAY_MODE=0

ORCHESTRATOR_SEED=42
LLM_TEMPERATURE=0.0
AF_SEED=42
AF_TEMPERATURE=0.0
AF_MAX_HISTORY_MESSAGES=18
AF_HISTORY_KEEP_TAIL=8

MAF_STRICT_JSON=1
MAF_MAX_ITERS=2
MAF_MIN_QUALITY_DELTA=0.05
MAF_RAG_MODE=per_step
MAF_RAG_K=8
MAF_RAG_MIN_SCORE=0.0
MAF_RAG_ALLOWED_DOMAINS=hospital,finance,ecommerce
MAF_RAG_ENFORCE_ROLLOUT=0

SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your_service_role_key
SUPABASE_BUCKET=exports
SIGNED_URL_EXPIRES_SECONDS=3600

INTEGRATIONS_JIRA_ENABLED=0
JIRA_STRICT_STARTUP_VALIDATION=0
```

Leave this blank until Vercel gives you the frontend URL:

```env
FRONTEND_ORIGIN=https://your-vercel-app.vercel.app
```

## 4.3 Backend verification after Railway deploy

After Railway gives you a backend URL:

```powershell
$API="https://your-railway-backend.up.railway.app"

curl "$API/health"
curl "$API/ready"
curl "$API/version"
curl "$API/rag/ready"
```

---

# Sprint Phase 5 — Vercel Frontend Deployment

## Status: ⏳ Pending

Use Vercel from monorepo root because your frontend depends on workspace packages.

Settings:

```text
Repository: zohaibShafqat2003/fyp-requirements-assistant
Branch: deploy/staging
Root Directory: .
Framework Preset: Next.js
Install Command: pnpm install
Build Command: pnpm --filter ui build
Output Directory: apps/ui/.next
```

Environment variable:

```env
NEXT_PUBLIC_API_URL=https://your-railway-backend.up.railway.app
```

After Vercel deploys, copy Vercel URL and add it to Railway:

```env
FRONTEND_ORIGIN=https://your-vercel-app.vercel.app
```

Then redeploy/restart Railway backend.

---

# Sprint Phase 6 — End-to-End Staging Test

## Status: ⏳ Pending

## 6.1 Test `/maf/hello`

```powershell
$API="https://your-railway-backend.up.railway.app"

$body = @{
  rich_brief = @{
    schema_version = "v2"
    title = "Hospital Management System"
    primary_objective = "Generate complete requirements for a hospital management system."
    scope = "System supports patient registration, appointments, doctor consultation, prescriptions, lab tests, billing, audit logs, and role-based access."
    domain = "healthcare"
    roles = @("Patient","Doctor","Clerk","Admin","Lab Technician","Pharmacist","Billing Officer")
    capabilities = @()
    constraints = @(
      "System must enforce role-based access control.",
      "System must keep audit logs.",
      "Acceptance criteria must be strict and testable."
    )
    quality_flags = @{}
    output_pack = "build"
    depth = "detailed"
    max_stories = 30
    success_metrics = @()
  }
} | ConvertTo-Json -Depth 20

Invoke-RestMethod -Method Post -Uri "$API/maf/hello" -ContentType "application/json" -Body $body
```

Expected:

```json
{
  "run_id": "...",
  "session_id": "..."
}
```

## 6.2 Check run artifacts

```powershell
$RUN_ID="paste-run-id"

curl "$API/maf/checkpoints/$RUN_ID"
curl "$API/maf/download/$RUN_ID"
curl "$API/maf/threads/$RUN_ID"
```

## 6.3 Test UI

Open:

```text
https://your-vercel-app.vercel.app
```

Confirm:

* ✅ Submit brief works.
* ✅ Run page opens using `run_id`.
* ✅ Trace stream loads.
* ✅ Checkpoints load.
* ✅ Download links work.
* ✅ Bundle ZIP generates.

---

# Sprint Phase 7 — Merge to Production

## Status: ⏳ Do Later

Only do this after staging is verified.

```powershell
git checkout main
git pull origin main
git merge deploy/staging
git push origin main
```

Then change Railway/Vercel production branch to:

```text
main
```

Use production env values:

```env
ENVIRONMENT=production
DATABASE_URL=production_supabase_url
SUPABASE_URL=production_supabase_url
SUPABASE_SERVICE_KEY=production_service_key
FRONTEND_ORIGIN=https://production-vercel-domain.vercel.app
```

---

# Final Sprint Checklist

## ✅ Done

* [x] Created `deploy/staging`.
* [x] Pushed `deploy/staging` to GitHub.
* [x] Fixed `requirements.txt`.
* [x] Added `python-docx`.
* [x] Added `reportlab`.
* [x] Fixed `pywin32` marker for Linux.
* [x] Verified `pip install -r requirements.txt`.
* [x] Fixed Dockerfile for Railway `$PORT`.
* [x] Dockerfile uses `requirements.txt`.
* [x] Added `alembic upgrade head` to container startup.
* [x] Added CORS support through `FRONTEND_ORIGIN`.
* [x] Verified `main.py` syntax with `py_compile`.
* [x] Improved UI API URL joining.

## ⚠️ Verify Before Railway

* [ ] Confirm `alembic.ini` has no real DB URL.
* [ ] Confirm `git status` is clean.
* [ ] Confirm backend starts locally.
* [ ] Confirm `/health` works locally.

## ⏳ Pending Deployment

* [ ] Rotate Supabase DB password.
* [ ] Create/confirm Supabase `exports` bucket.
* [ ] Create Railway backend service.
* [ ] Add Railway env vars.
* [ ] Verify Railway `/health`, `/ready`, `/rag/ready`.
* [ ] Create Vercel frontend service.
* [ ] Add `NEXT_PUBLIC_API_URL`.
* [ ] Add Vercel URL to Railway `FRONTEND_ORIGIN`.
* [ ] Run full `/maf/hello` test.
* [ ] Test frontend E2E.
* [ ] Merge `deploy/staging` to `main` after staging passes.
