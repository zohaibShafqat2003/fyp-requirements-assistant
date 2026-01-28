# Phase 4 Setup Guide - Supabase Storage

## Prerequisites

You need a Supabase project with Storage enabled. This guide shows how to set it up.

## Step 1: Create Supabase Project (if you don't have one)

1. Go to https://supabase.com
2. Sign in / Create account
3. Click "New Project"
4. Enter project details:
   - Name: `aimares-storage` (or your choice)
   - Database Password: (save this securely)
   - Region: Choose closest to you
5. Wait for project to provision (~2 minutes)

## Step 2: Create Storage Bucket

1. In your Supabase dashboard, go to **Storage** (left sidebar)
2. Click **"New bucket"**
3. Create bucket:
   - Name: `exports`
   - Public bucket: ✅ **YES** (for direct download links)
   - File size limit: 50 MB (adjust as needed)
4. Click "Create bucket"

## Step 3: Get API Credentials

1. Go to **Settings** → **API** (left sidebar)
2. Copy these values:
   - **Project URL**: `https://xxxxx.supabase.co`
   - **service_role key** (NOT anon key): `eyJhb...` (secret key)

⚠️ **Important**: Use `service_role` key, not `anon` key. Service role bypasses RLS.

## Step 4: Configure Environment Variables

Add to your `.env` file in `apps/api/`:

```bash
# Supabase Storage (Phase 4)
SUPABASE_URL=https://YOUR_PROJECT_ID.supabase.co
SUPABASE_SERVICE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
SUPABASE_BUCKET=exports
```

## Step 5: Verify Setup

Test connection:

```powershell
cd apps/api
.\.venv\Scripts\python.exe -c "from storage.supabase import SupabaseStorage; s = SupabaseStorage(); print('✅ Supabase connected')"
```

Should output: `✅ Supabase connected`

## Step 6: Run a Pipeline and Verify Artifacts

1. Start server (without --reload):
   ```powershell
   cd apps/api
   .\.venv\Scripts\python.exe -m uvicorn main:app --port 8000
   ```

2. Create session and run pipeline via UI

3. Verify artifacts:
   ```powershell
   .\.venv\Scripts\python.exe -m db._verify_phase4 <session_id>
   ```

4. Check Supabase dashboard:
   - Go to **Storage** → **exports**
   - Should see folder named `{run_id}/`
   - Should see files: `bundle.zip`, `stories.md`, `quality.json`, etc.

## Troubleshooting

### Error: "SUPABASE_URL and SUPABASE_SERVICE_KEY must be set"
- Check `.env` file exists in `apps/api/`
- Verify variable names are exact (case-sensitive)
- Restart server after changing `.env`

### Error: "Bucket 'exports' not found"
- Create bucket in Supabase dashboard (Step 2)
- Verify bucket name matches `SUPABASE_BUCKET` in `.env`

### Error: "Permission denied" or 403
- You're using `anon` key instead of `service_role` key
- Get the **service_role** key from Settings → API

### Files not appearing in bucket
- Check server logs for upload errors
- Verify pipeline completed successfully
- Check artifact persistence didn't throw exceptions

## Alternative: Railway Volume (Optional)

If you prefer filesystem storage instead of Supabase:

1. Create `storage/railway.py` with filesystem adapter
2. Store files in `/app/exports` volume
3. Serve via FastAPI static files or signed URLs

Phase 4 design supports swapping storage backends via the `StorageAdapter` interface.

## Next Steps

Once Phase 4 is working:
- ✅ Artifacts persist to Supabase
- ✅ Database records created
- ✅ Download URLs accessible
- ✅ Ready for Phase 5 (advanced features)

