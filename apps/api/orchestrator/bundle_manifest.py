# -*- coding: utf-8 -*-
"""
Step 3: Bundle Manifest & Checksums

Provides tamper-evident downloads by generating:
- manifest.json: Full provenance (versions, fingerprints, file hashes)
- checksums.txt: Standard SHA-256 checksums for independent verification

This module is side-effect free (no DB writes).
"""
import hashlib
import json
import importlib.metadata as md
from datetime import datetime, timezone
from typing import Dict, List, Optional, TypedDict


# Schema version for manifest format
MANIFEST_SCHEMA_VERSION = "bundle-manifest/v2"


class FileEntry(TypedDict, total=False):
    """Metadata for a single file in the bundle."""
    name: str           # Filename (e.g., "bundle.zip")
    kind: str           # Artifact kind (e.g., "bundle_zip")
    storage_key: str    # Object storage path
    content_type: str   # MIME type
    bytes: int          # File size
    sha256: str         # SHA-256 hash
    self_excluded: bool  # True if intentionally excluded from integrity set


class Fingerprints(TypedDict, total=False):
    """Version fingerprints for reproducibility."""
    config_fingerprint: Optional[str]
    rules_version: Optional[str]
    glossary_version: Optional[str]
    index_version: Optional[str]
    prompts_hash: Optional[str]
    # Phase 9: explicit, academically defensible provenance fields
    rag_manifest_hash: Optional[str]
    workflow_version: Optional[str]
    prompts_version: Optional[str]


class ManifestMeta(TypedDict, total=False):
    """Metadata for the manifest header."""
    session_id: str
    run_id: str
    bundle_version: int
    domain: Optional[str]
    summary: Optional[str]
    timezone: str
    generated_at_utc: str
    fingerprints: Fingerprints
    maf: dict
    # Phase 9: required provenance fields
    rag_manifest_hash: Optional[str]
    workflow_version: Optional[str]
    prompts_version: Optional[str]
    rules_version: Optional[str]
    run_config: dict


def _agent_framework_version() -> str:
    """Best-effort AF version for provenance.

    Prefers the umbrella dist `agent-framework` if installed; falls back to
    `agent-framework-core`. Returns "unknown" if not available.
    """

    for dist in ("agent-framework", "agent-framework-core"):
        try:
            v = md.version(dist)
            if v:
                return str(v)
        except Exception:
            continue
    return "unknown"


def compute_sha256_bytes(data: bytes) -> str:
    """
    Compute SHA-256 hash of bytes.
    
    Args:
        data: Raw bytes to hash
        
    Returns:
        Lowercase hex string of SHA-256 hash
    """
    return hashlib.sha256(data).hexdigest()


def compute_sha256_file(filepath: str) -> str:
    """
    Compute SHA-256 hash of a file.
    
    Args:
        filepath: Path to file
        
    Returns:
        Lowercase hex string of SHA-256 hash
    """
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def build_checksums_txt(files: List[FileEntry]) -> bytes:
    """
    Build checksums.txt in standard format.
    
    Format:
        <sha256>  <filename>
        <sha256>  <filename>
    
    Args:
        files: List of file entries with sha256 and name
        
    Returns:
        UTF-8 encoded bytes of checksums.txt
    """
    lines = []
    for f in files:
        if f.get("sha256") and f.get("name"):
            # Standard format: hash followed by two spaces and filename
            lines.append(f"{f['sha256']}  {f['name']}")
    
    content = "\n".join(sorted(lines))  # Sort for determinism
    if content:
        content += "\n"  # Trailing newline
    
    return content.encode("utf-8")


def build_manifest_json(
    meta: ManifestMeta,
    files: List[FileEntry],
) -> bytes:
    """
    Build manifest.json with full provenance.
    
    Args:
        meta: Manifest metadata (session, run, versions, etc.)
        files: List of file entries
        
    Returns:
        UTF-8 encoded bytes of manifest.json (pretty-printed)
    """
    manifest = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "session_id": meta.get("session_id"),
        "run_id": meta.get("run_id"),
        "bundle_version": meta.get("bundle_version", 1),
        "domain": meta.get("domain"),
        "summary": meta.get("summary"),
        "timezone": meta.get("timezone", "UTC"),
        "generated_at_utc": meta.get("generated_at_utc") or datetime.now(timezone.utc).isoformat(),
        "agent_framework_version": _agent_framework_version(),
        # Phase 9 provenance
        "rag_manifest_hash": meta.get("rag_manifest_hash") or (meta.get("fingerprints") or {}).get("rag_manifest_hash"),
        "workflow_version": meta.get("workflow_version") or (meta.get("fingerprints") or {}).get("workflow_version"),
        "prompts_version": meta.get("prompts_version") or (meta.get("fingerprints") or {}).get("prompts_version") or (meta.get("fingerprints") or {}).get("prompts_hash"),
        "rules_version": meta.get("rules_version") or (meta.get("fingerprints") or {}).get("rules_version"),
        "run_config": meta.get("run_config") or {},
        "fingerprints": meta.get("fingerprints", {}),
        "maf": meta.get("maf", {}),
        "files": [],
    }

    for f in files:
        entry = {
            "name": f.get("name"),
            "kind": f.get("kind"),
            "storage_key": f.get("storage_key"),
            "content_type": f.get("content_type"),
            "bytes": f.get("bytes"),
            "sha256": f.get("sha256"),
        }
        if "self_excluded" in f:
            entry["self_excluded"] = bool(f.get("self_excluded"))
        manifest["files"].append(entry)
    
    # Pretty print with sorted keys for determinism
    return json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False).encode("utf-8")


def parse_checksums_txt(data: bytes) -> Dict[str, str]:
    """
    Parse checksums.txt into a dict of filename -> sha256.
    
    Args:
        data: Raw bytes of checksums.txt
        
    Returns:
        Dict mapping filename to sha256 hash
    """
    result = {}
    for line in data.decode("utf-8").strip().split("\n"):
        if line and "  " in line:
            sha256, filename = line.split("  ", 1)
            result[filename] = sha256
    return result


def parse_manifest_json(data: bytes) -> dict:
    """
    Parse manifest.json into a dict.
    
    Args:
        data: Raw bytes of manifest.json
        
    Returns:
        Parsed manifest dict
    """
    return json.loads(data.decode("utf-8"))


def assert_manifest_checksums_consistent(manifest: dict, checksums_txt: str) -> None:
    """Phase G — Assert that manifest['files'] and checksums.txt are exactly consistent.

    Rules enforced:
    1. checksums.txt must NOT list itself.
    2. manifest['files'] must include 'checksums.txt' (as a self_excluded placeholder).
    3. Every non-self_excluded name in manifest['files'] must appear in checksums.txt.
    4. Every name in checksums.txt must appear in manifest['files'] (no extras).

    Raises RuntimeError with a descriptive message on any violation.
    """
    files = manifest.get("files") or []

    # Names from manifest excluding self-excluded entries.
    manifest_names: set[str] = set()
    has_checksums_entry = False
    for f in files:
        if not isinstance(f, dict):
            continue
        name = f.get("name") or ""
        if not name:
            continue
        if f.get("self_excluded"):
            if name == "checksums.txt":
                has_checksums_entry = True
            continue
        manifest_names.add(name)

    if not has_checksums_entry:
        raise RuntimeError(
            "manifest.files must include a 'checksums.txt' self_excluded placeholder "
            "(required for self-describing bundles)"
        )

    # Names from checksums.txt.
    cs_names: set[str] = set()
    for line in checksums_txt.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) < 2:
            continue
        cs_names.add(parts[1].strip())

    if "checksums.txt" in cs_names:
        raise RuntimeError(
            "checksums.txt must not include itself "
            "(self-referential checksums break independent verification)"
        )

    # manifest.json is a self-describing meta file — it can appear in
    # checksums.txt to prove integrity but cannot list itself in files[].
    # Exclude it from the symmetric-diff comparison.
    cs_names.discard("manifest.json")

    missing_in_checksums = sorted(manifest_names - cs_names)
    extra_in_checksums = sorted(cs_names - manifest_names)

    if missing_in_checksums or extra_in_checksums:
        raise RuntimeError(
            f"manifest.files[] vs checksums.txt mismatch — "
            f"missing_in_checksums={missing_in_checksums} "
            f"extra_in_checksums={extra_in_checksums}"
        )


def verify_file_integrity(
    files: List[FileEntry],
    checksums: Dict[str, str],
) -> List[Dict]:
    """
    Verify file integrity against checksums.
    
    Args:
        files: List of file entries from DB/manifest
        checksums: Dict from checksums.txt (filename -> sha256)
        
    Returns:
        List of mismatches: [{name, expected, actual, status}]
    """
    mismatches = []
    
    for f in files:
        name = f.get("name")
        expected = f.get("sha256")
        actual = checksums.get(name)
        
        if not name:
            continue
            
        if not actual:
            mismatches.append({
                "name": name,
                "expected": expected,
                "actual": None,
                "status": "missing_in_checksums",
            })
        elif expected and actual != expected:
            mismatches.append({
                "name": name,
                "expected": expected,
                "actual": actual,
                "status": "hash_mismatch",
            })
    
    # Also check for files in checksums but not in manifest
    manifest_names = {f.get("name") for f in files if f.get("name")}
    for name, sha256 in checksums.items():
        if name not in manifest_names:
            mismatches.append({
                "name": name,
                "expected": None,
                "actual": sha256,
                "status": "extra_in_checksums",
            })
    
    return mismatches

