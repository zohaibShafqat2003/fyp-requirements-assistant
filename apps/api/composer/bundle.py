# -*- coding: utf-8 -*-
"""
L5 – Bundle & Manifest utilities (Phase 6)
Builds manifest.json and a ZIP bundle for all artifacts.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import datetime, timezone
from io import BytesIO
from typing import Dict, Any

import zipfile

from .models import Artifact, BundleArtifacts


def _sha256_bytes(data: bytes) -> str:
    """Compute hex SHA-256 hash of bytes."""
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def build_manifest(
    *,
    run_id: str,
    domain_id: str | None,
    artifacts: Dict[str, Artifact],
    extra: Dict[str, Any] | None = None,
) -> bytes:
    """
    Build a manifest.json for a run.

    NOTE: This manifest is not strictly deterministic across runs
    because it includes run_id and generated_at. For FYP purposes,
    this is acceptable as an operational metadata artifact.
    """
    artifact_entries = []

    for name, art in sorted(artifacts.items(), key=lambda kv: kv[0]):
        artifact_entries.append(
            {
                "name": name,
                "content_type": art.content_type,
                "size_bytes": len(art.data),
                "sha256": _sha256_bytes(art.data),
            }
        )

    manifest: Dict[str, Any] = {
        "version": "v1",
        "run_id": run_id,
        "domain": domain_id or "unknown",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "artifacts": artifact_entries,
    }

    if extra:
        manifest["meta"] = extra

    return json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")


def build_zip_bundle(
    *,
    artifacts: Dict[str, Artifact],
    manifest_bytes: bytes,
) -> bytes:
    """
    Build an in-memory ZIP archive containing:
    - all artifacts (srs.md, stories.json, etc.)
    - manifest.json
    """
    buf = BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        # Write artifacts
        for name, art in artifacts.items():
            zf.writestr(name, art.data)
        # Write manifest.json only if not already in artifacts (prevent duplicate)
        if "manifest.json" not in artifacts:
            zf.writestr("manifest.json", manifest_bytes)

    buf.seek(0)
    return buf.getvalue()
