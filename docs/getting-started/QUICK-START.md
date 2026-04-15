# AIMARES Quick Start Guide

## 🚀 Running the Project Locally (Windows)

### Prerequisites
- Python 3.10+
- Node.js 18+
- pnpm 9+

---

## Backend Setup

### First Time Setup
```powershell
# Navigate to backend directory
cd apps/api

# Create virtual environment
py -3.10 -m venv .venv

# Activate virtual environment (Windows)
.venv\Scripts\activate

# Upgrade pip
python -m pip install --upgrade pip

# Install dependencies
pip install -r requirements-lock.txt

# Set up environment variables
# Create .env file with required variables (see .env.example)

# Run database migrations
alembic upgrade head
```

### Running the Backend
```powershell
# From apps/api directory with venv activated
python -m uvicorn main:app --reload --port 8000
```

**Backend will be available at:** http://localhost:8000

**API Documentation:** http://localhost:8000/docs

---

## Frontend Setup

### First Time Setup
```powershell
# Navigate to project root
cd c:\Users\DELL\Documents\fyp-requirements-assistant

# Install all dependencies (monorepo)
pnpm install
```

### Running the Frontend
```powershell
# From project root
pnpm dev
```

**Frontend will be available at:** http://localhost:3000

---

## Running Both Together

### Terminal 1 - Backend
```powershell
cd apps/api
.venv\Scripts\activate
python -m uvicorn main:app --reload --port 8000
```

### Terminal 2 - Frontend
```powershell
cd c:\Users\DELL\Documents\fyp-requirements-assistant
pnpm dev
```

---

## Docker Setup (Alternative)

```powershell
# From project root
docker-compose up --build
```

- **UI**: http://localhost:3000
- **API**: http://localhost:8000/docs

---

## Common Commands

### Backend Commands
```powershell
# Activate venv
cd apps/api
.venv\Scripts\activate

# Run tests
pytest

# Check code quality
ruff check .
black --check .

# Create new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head
```

### Frontend Commands
```powershell
# From project root

# Type checking
pnpm typecheck

# Linting
pnpm lint

# Build for production
pnpm build
```

---

## Environment Variables

### Backend (.env in apps/api/)
```bash
# Gemini LLM
GEMINI_API_KEY=your_key_here
GEMINI_MODEL_ID=gemini-2.5-flash
MODEL_PROVIDER=gemini
LLM_TEMPERATURE=0.0
ORCHESTRATOR_SEED=42

# Database (Supabase)
DATABASE_URL=postgresql://...

# Storage (Supabase)
SUPABASE_URL=https://...
SUPABASE_SERVICE_KEY=...
SUPABASE_BUCKET=exports

# RAG
RAG_ENABLED=true
```

### Frontend (.env.local in apps/ui/)
```bash
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## Testing the System

1. **Start both backend and frontend** (see above)
2. **Open browser**: http://localhost:3000
3. **Create a session**:
   - Select domain (Hospital/School/E-commerce)
   - Enter project title
   - Add project scope
   - Click "Run"
4. **Watch live trace** as the pipeline executes
5. **View results** when complete:
   - Trace tab: Execution log
   - Quality tab: INVEST/ISO scores
   - Gaps tab: Coverage analysis
6. **Download artifacts** (stories, SRS, bundle)

---

## Troubleshooting

### Backend Issues

**Problem**: `ModuleNotFoundError`
```powershell
# Solution: Ensure venv is activated and dependencies installed
cd apps/api
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements-lock.txt
```

**Problem**: Database connection error
```powershell
# Solution: Check DATABASE_URL in .env
# Ensure Supabase connection pooler is used (port 6543)
```

**Problem**: FAISS not found
```powershell
# Solution: Build RAG index
cd apps/api
.venv\Scripts\activate
python -m rag.builder --domain hospital
```

### Frontend Issues

**Problem**: Module not found
```powershell
# Solution: Reinstall dependencies
pnpm install
```

**Problem**: API connection refused
```powershell
# Solution: Ensure backend is running on port 8000
# Check NEXT_PUBLIC_API_URL in .env.local
```

---

## Quick Reference

| Command | Purpose |
|---------|---------|
| `.venv\Scripts\activate` | Activate Python virtual environment |
| `python -m uvicorn main:app --reload --port 8000` | Start backend dev server |
| `pnpm dev` | Start frontend dev server |
| `alembic upgrade head` | Apply database migrations |
| `pytest` | Run backend tests |
| `pnpm typecheck` | Check TypeScript types |

---

## Next Steps

- Read [README.md](../../README.md) for project overview
- Read [ARCHITECTURE.md](../architecture/ARCHITECTURE.md) for system design
- Read [PROGRESS.md](../progress/PROGRESS.md) for implementation status
- Check [docs/](../) for layer-specific documentation

---

**Project**: AIMARES - AI-Assisted Multi-Agent Requirements Engineering System  
**Status**: ✅ All 7 Layers (L0-L6) Complete  
**Last Updated**: February 2026
