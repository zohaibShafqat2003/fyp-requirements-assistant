"""
Artifact persistence helper module.

Provides high-level API for storing generated outputs to Supabase Storage + DB.
"""
import os
import json
from typing import TypedDict, Optional
from sqlalchemy.orm import Session

from db import repo
from storage.supabase import SupabaseStorage


SIGNED_URL_EXPIRES_SECONDS = int(os.getenv("SIGNED_URL_EXPIRES_SECONDS", "3600"))

storage = SupabaseStorage()


class ArtifactMeta(TypedDict):
    """Metadata returned after storing an artifact (for manifest generation)."""
    name: str           # Filename
    kind: str           # Artifact kind
    storage_key: str    # Object storage path
    content_type: str   # MIME type
    bytes: int          # File size
    sha256: str         # SHA-256 hash


def store_artifact_bytes(
    *,
    db: Session,
    run_id: str,
    kind: str,
    filename: str,
    data: bytes,
    content_type: str,
) -> ArtifactMeta:
    """
    Store artifact bytes in Supabase Storage + DB.
    
    Args:
        db: Database session
        run_id: Run identifier
        kind: Artifact type (stories_md, srs_md, quality_json, etc.)
        filename: Filename (e.g., "stories.md")
        data: Raw bytes
        content_type: MIME type (e.g., "text/markdown")
        
    Returns:
        ArtifactMeta with file metadata for manifest generation
    """
    # Key convention: {run_id}/{filename}
    key = f"{run_id}/{filename}"
    
    # Upload to Supabase Storage
    meta = storage.put_bytes(key=key, data=data, content_type=content_type)
    
    # Insert DB record
    repo.insert_artifact(
        db,
        run_id=run_id,
        kind=kind,
        storage_key=meta.key,
        content_type=meta.content_type,
        bytes_=meta.bytes,
        sha256=meta.sha256,
    )
    
    # Return metadata for manifest tracking
    return ArtifactMeta(
        name=filename,
        kind=kind,
        storage_key=meta.key,
        content_type=meta.content_type,
        bytes=meta.bytes,
        sha256=meta.sha256,
    )


def store_artifact_file(
    *,
    db: Session,
    run_id: str,
    kind: str,
    filename: str,
    path: str,
    content_type: str,
) -> ArtifactMeta:
    """
    Store artifact from file path.
    
    Args:
        db: Database session
        run_id: Run identifier
        kind: Artifact type
        filename: Filename for storage
        path: Local file path to read
        content_type: MIME type
        
    Returns:
        ArtifactMeta with file metadata for manifest generation
    """
    with open(path, "rb") as f:
        data = f.read()
    
    return store_artifact_bytes(
        db=db,
        run_id=run_id,
        kind=kind,
        filename=filename,
        data=data,
        content_type=content_type,
    )
