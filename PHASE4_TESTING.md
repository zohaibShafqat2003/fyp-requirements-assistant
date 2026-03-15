# Phase 4 Testing Instructions

## Prerequisites
Make sure both servers are running:

### Terminal 1 - API Server
```bash
cd apps/api
.venv\Scripts\activate
python -m uvicorn main:app --reload --port 8000
```

### Terminal 2 - UI Server (optional, for visual testing)
```bash
cd apps/ui
pnpm dev
```

## Option 1: Automated Test Script

Run the automated end-to-end test:

```bash
cd apps/api
.venv\Scripts\python.exe _test_phase4_e2e.py
```

This will:
1. Create a new session
2. Start a pipeline run
3. Wait for completion (1-2 minutes)
4. Verify all artifacts uploaded to Supabase
5. Check that signed URLs are accessible

## Option 2: Manual Testing via UI

1. Open http://localhost:3000
2. Enter a brief (e.g., "Build a simple todo list app")
3. Click "Generate Requirements"
4. Wait for pipeline to complete (watch the events)
5. Verify download links appear
6. Click each download link to verify files are accessible

## Option 3: Manual Testing via API

```bash
# 1. Create session
curl -X POST http://localhost:8000/sessions/ \
  -H "Content-Type: application/json" \
  -d "{\"requirements\":\"Build a todo app\",\"domain\":\"productivity\"}"

# Save the session ID from response

# 2. Start run
curl -X POST http://localhost:8000/crew/run/{SESSION_ID} \
  -H "Content-Type: application/json" \
  -d "{\"requirements\":\"Build a todo app\",\"domain\":\"productivity\"}"

# 3. Wait 1-2 minutes, then check artifacts
curl http://localhost:8000/download/{SESSION_ID}

# 4. Verify the response contains signed URLs for all artifacts
```

## Expected Results

✅ All artifacts uploaded to Supabase Storage
✅ Signed URLs generated with 1-hour expiry
✅ Database records created in `artifacts` table
✅ Files downloadable from signed URLs

## What to Check in Supabase Dashboard

1. Go to https://supabase.com/dashboard
2. Select your project
3. Navigate to Storage → exports bucket
4. Verify files exist with pattern: `{run_id}/bundle.zip`, etc.
5. Navigate to Table Editor → artifacts
6. Verify records exist with storage_key, size, checksum

## Troubleshooting

- **"Quota exceeded"**: Wait for Gemini API quota to reset
- **"Connection error"**: Check API server is running on port 8000
- **"Artifacts not ready"**: Pipeline still running, wait longer
- **"Storage error"**: Check SUPABASE_URL and SUPABASE_SERVICE_KEY in apps/api/.env
