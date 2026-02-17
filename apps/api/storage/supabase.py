"""
Supabase Storage adapter for artifact persistence.

Uses Supabase Storage buckets for durable, downloadable artifacts with signed URLs.
"""
import hashlib
import os

from .base import StorageAdapter, StoredObject


SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")
SUPABASE_BUCKET = os.getenv("SUPABASE_BUCKET", "exports")

# Lazy import to avoid loading at module import time
_client = None


def _get_client():
    """Lazy load Supabase client with credential check."""
    global _client
    if _client is None:
        if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
            raise RuntimeError(
                "SUPABASE_URL and SUPABASE_SERVICE_KEY must be set. "
                "Add them to .env file."
            )
        
        from supabase import create_client

        # Some supabase client versions warn if the storage endpoint base URL
        # does not end with '/'. Normalize once here.
        supabase_url = str(SUPABASE_URL).rstrip("/") + "/"
        _client = create_client(supabase_url, SUPABASE_SERVICE_KEY)
    return _client


class SupabaseStorage(StorageAdapter):
    """
    Supabase Storage implementation with signed URLs.
    
    Artifacts stored in private bucket with path convention:
        {run_id}/bundle.zip
        {run_id}/stories.md
        etc.
    """
    
    def put_bytes(self, *, key: str, data: bytes, content_type: str) -> StoredObject:
        """
        Upload bytes to Supabase Storage.
        
        Uses upsert=True for idempotency (same run_id always overwrites).
        """
        sha = hashlib.sha256(data).hexdigest()
        
        client = _get_client()
        
        # Upload with upsert (overwrites if exists)
        client.storage.from_(SUPABASE_BUCKET).upload(
            path=key,
            file=data,
            file_options={"content-type": content_type, "upsert": "true"},
        )
        
        return StoredObject(
            key=key,
            content_type=content_type,
            bytes=len(data),
            sha256=sha,
        )
    
    def signed_url(self, *, key: str, expires_in: int) -> str:
        """
        Get signed URL for private artifact.
        
        Returns temporary URL that expires after expires_in seconds.
        """
        client = _get_client()
        
        # Create signed URL - returns dict with various possible key names
        res = client.storage.from_(SUPABASE_BUCKET).create_signed_url(key, expires_in)
        
        # Handle different response formats from different client versions
        if isinstance(res, dict):
            return (
                res.get("signedURL") or 
                res.get("signedUrl") or 
                res.get("signed_url") or 
                ""
            )
        return ""
