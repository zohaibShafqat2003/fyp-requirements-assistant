# -*- coding: utf-8 -*-
"""
RAG FAISS Index Loader (Step 4: Pinned Version Support)

This module provides the search interface with:
- Manifest integrity verification
- Support for pinned index versions
- Loaded index identity tracking

Usage:
    # Load default (latest) index
    loader = RagIndexLoader()
    loader.load()
    
    # Load specific pinned version
    loader = RagIndexLoader(pinned_manifest_hash="abc123...")
    loader.load()
    
    # Search
    hits, manifest = loader.search(query, filters, k=10)
    
    # Get identity
    identity = loader.get_identity()
"""
from __future__ import annotations

import json
import hashlib
from pathlib import Path
from typing import Tuple, List, Dict, Any, Optional
from dataclasses import dataclass
import threading

import faiss
import pandas as pd

from .models import RagHit, RagSearchFilters
from .glossary import load_hospital_glossary, normalize_text, DomainGlossary


# Default build directory (legacy compatibility)
DATA_ROOT = Path(__file__).parent / "data"
BUILD_DIR = Path(__file__).parent / "build"


def compute_sha256_file(filepath: Path) -> str:
    """Compute SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def compute_sha256_bytes(data: bytes) -> str:
    """Compute SHA-256 hash of bytes."""
    return hashlib.sha256(data).hexdigest()


@dataclass
class IndexIdentity:
    """Loaded index identity for ops/replay."""
    domain: str
    glossary_version: str
    index_version: str
    manifest_hash: str
    total_chunks: int
    embedding_model: str
    faiss_index_type: str
    built_at_utc: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "domain": self.domain,
            "glossary_version": self.glossary_version,
            "index_version": self.index_version,
            "manifest_hash": self.manifest_hash,
            "total_chunks": self.total_chunks,
            "embedding_model": self.embedding_model,
            "faiss_index_type": self.faiss_index_type,
            "built_at_utc": self.built_at_utc,
        }


class ManifestVerificationError(Exception):
    """Raised when manifest verification fails."""
    pass


class IndexNotFoundError(Exception):
    """Raised when requested index version is not found."""
    pass


class RagIndexLoader:
    """
    RAG index loader with manifest verification and pinning support.
    
    Supports two modes:
    1. Legacy mode: Load from BUILD_DIR (backward compatible)
    2. Versioned mode: Load from faiss_build/<domain>/<glossary>/<index>/
    
    When pinned_manifest_hash is provided, the loader will:
    1. Search for the index with that manifest hash
    2. Verify the manifest matches the pinned hash
    3. Verify file checksums match manifest
    """
    
    def __init__(
        self,
        pinned_manifest_hash: Optional[str] = None,
        build_dir: Optional[Path] = None,
        verify_checksums: bool = True,
    ):
        self.pinned_manifest_hash = pinned_manifest_hash
        self.build_dir = build_dir or BUILD_DIR
        self.verify_checksums = verify_checksums
        
        # State
        self._index: Optional[faiss.Index] = None
        self._chunks_df: Optional[pd.DataFrame] = None
        self._manifest: Optional[Dict] = None
        self._manifest_hash: Optional[str] = None
        self._model = None
        self._glossary: Optional[DomainGlossary] = None
        self._identity: Optional[IndexIdentity] = None
        self._loaded = False
    
    def _find_index_by_manifest_hash(self, target_hash: str) -> Optional[Path]:
        """
        Find index directory by manifest hash.
        
        Searches through all versioned index directories and returns
        the one with matching manifest hash.
        """
        # Search in versioned structure: build_dir/<domain>/<glossary>/<version>/
        for domain_dir in self.build_dir.iterdir():
            if not domain_dir.is_dir():
                continue
            for glossary_dir in domain_dir.iterdir():
                if not glossary_dir.is_dir():
                    continue
                for version_dir in glossary_dir.iterdir():
                    if not version_dir.is_dir():
                        continue
                    manifest_path = version_dir / "manifest.json"
                    if manifest_path.exists():
                        with open(manifest_path, "rb") as f:
                            content = f.read()
                        manifest_hash = compute_sha256_bytes(content)
                        if manifest_hash == target_hash:
                            return version_dir
        return None
    
    def _get_latest_index_dir(self) -> Path:
        """
        Get the latest index directory.
        
        For legacy mode, returns BUILD_DIR directly.
        For versioned mode, finds the most recent version.
        """
        # Check for versioned structure
        has_versioned = False
        latest_dir = None
        latest_time = None
        
        for domain_dir in self.build_dir.iterdir():
            if not domain_dir.is_dir():
                continue
            # Check if this looks like a domain directory (has subdirs)
            for glossary_dir in domain_dir.iterdir():
                if not glossary_dir.is_dir():
                    continue
                for version_dir in glossary_dir.iterdir():
                    if not version_dir.is_dir():
                        continue
                    manifest_path = version_dir / "manifest.json"
                    if manifest_path.exists():
                        has_versioned = True
                        mtime = manifest_path.stat().st_mtime
                        if latest_time is None or mtime > latest_time:
                            latest_time = mtime
                            latest_dir = version_dir
        
        if has_versioned and latest_dir:
            return latest_dir
        
        # Legacy mode: return BUILD_DIR directly
        return self.build_dir
    
    def _verify_manifest(self, index_dir: Path) -> Tuple[Dict, str]:
        """
        Load and verify manifest integrity.
        
        Returns:
            (manifest_dict, manifest_hash)
        
        Raises:
            ManifestVerificationError if verification fails
        """
        manifest_path = index_dir / "manifest.json"
        
        if not manifest_path.exists():
            raise ManifestVerificationError(f"Manifest not found: {manifest_path}")
        
        # Load and compute hash
        with open(manifest_path, "rb") as f:
            manifest_bytes = f.read()
        
        manifest_hash = compute_sha256_bytes(manifest_bytes)
        
        # Verify against pinned hash if provided
        if self.pinned_manifest_hash and manifest_hash != self.pinned_manifest_hash:
            raise ManifestVerificationError(
                f"Manifest hash mismatch. Expected {self.pinned_manifest_hash}, "
                f"got {manifest_hash}"
            )
        
        # Parse manifest
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        
        # Verify checksum file if present
        checksum_path = index_dir / "manifest.sha256"
        if checksum_path.exists():
            with open(checksum_path, "r") as f:
                checksum_line = f.read().strip()
            recorded_hash = checksum_line.split()[0]
            if recorded_hash != manifest_hash:
                raise ManifestVerificationError(
                    f"Checksum file mismatch. Recorded {recorded_hash}, "
                    f"computed {manifest_hash}"
                )
        
        return manifest, manifest_hash
    
    def _verify_file_checksums(self, index_dir: Path, manifest: Dict) -> None:
        """
        Verify file checksums match manifest.
        
        Raises:
            ManifestVerificationError if any file hash doesn't match
        """
        files = manifest.get("files", {})
        
        for filename, file_info in files.items():
            if filename == "manifest.json":
                continue  # Already verified
            
            filepath = index_dir / filename
            if not filepath.exists():
                raise ManifestVerificationError(f"File not found: {filepath}")
            
            expected_hash = file_info.get("sha256")
            if expected_hash:
                actual_hash = compute_sha256_file(filepath)
                if actual_hash != expected_hash:
                    raise ManifestVerificationError(
                        f"File hash mismatch for {filename}. "
                        f"Expected {expected_hash}, got {actual_hash}"
                    )
    
    def load(self) -> None:
        """
        Load the index with verification.
        
        If pinned_manifest_hash is set, loads that specific version.
        Otherwise loads the latest available version.
        """
        if self._loaded:
            return
        
        # Find index directory
        if self.pinned_manifest_hash:
            index_dir = self._find_index_by_manifest_hash(self.pinned_manifest_hash)
            if not index_dir:
                raise IndexNotFoundError(
                    f"No index found with manifest hash: {self.pinned_manifest_hash}"
                )
            print(f"✅ RAG: Loaded pinned index {index_dir.relative_to(BUILD_DIR)}")
        else:
            index_dir = self._get_latest_index_dir()
            print(f"✅ RAG: Loaded latest index {index_dir.relative_to(BUILD_DIR)}")
        
        # Try versioned manifest first
        manifest_path = index_dir / "manifest.json"
        if manifest_path.exists():
            # Versioned mode with verification
            self._manifest, self._manifest_hash = self._verify_manifest(index_dir)
            
            if self.verify_checksums:
                self._verify_file_checksums(index_dir, self._manifest)
            
            # Load artifacts - check for versioned names first
            vectors_path = index_dir / "vectors.faiss"
            meta_path = index_dir / "meta.parquet"
            
            # Fall back to legacy names if needed
            if not meta_path.exists():
                meta_path = index_dir / "chunks.parquet"
        else:
            # Legacy mode (no manifest verification)
            vectors_path = index_dir / "vectors.faiss"
            meta_path = index_dir / "chunks.parquet"
            
            legacy_manifest_path = index_dir / "manifest.json"
            if legacy_manifest_path.exists():
                with open(legacy_manifest_path, "r", encoding="utf-8") as f:
                    self._manifest = json.load(f)
                with open(legacy_manifest_path, "rb") as f:
                    self._manifest_hash = compute_sha256_bytes(f.read())
            else:
                self._manifest = {"corpus_version": "legacy", "faiss_type": "FlatIP", "faiss_params": {}}
                self._manifest_hash = "legacy"
        
        # Load FAISS index
        if not vectors_path.exists():
            raise IndexNotFoundError(f"FAISS index not found: {vectors_path}")
        
        self._index = faiss.read_index(str(vectors_path))
        
        # Load chunks/meta
        if not meta_path.exists():
            raise IndexNotFoundError(f"Metadata not found: {meta_path}")
        
        self._chunks_df = pd.read_parquet(meta_path)
        
        # Load embedding model (cached)
        from rag.embeddings import get_embed_model
        self._model = get_embed_model()
        
        # Load glossary
        self._glossary = load_hospital_glossary()
        
        # Build identity
        self._build_identity()
        
        self._loaded = True
        
        # Log loaded build details for debugging
        if self._manifest:
            print(f"📦 RAG Manifest: hash={self._manifest_hash[:12]}..., chunks={self._manifest.get('corpus', {}).get('total_chunks', 'unknown')}, built={self._manifest.get('built_at_utc', 'unknown')}")
    
    def _build_identity(self) -> None:
        """Build index identity from manifest."""
        manifest = self._manifest or {}
        
        # Handle both legacy and versioned manifests
        domain = manifest.get("domain") or "hospital"
        glossary_version = manifest.get("glossary_version") or manifest.get("corpus_version", "v1")
        index_version = manifest.get("index_version") or "legacy"
        total_chunks = len(self._chunks_df) if self._chunks_df is not None else 0
        
        embedding_info = manifest.get("embedding", {})
        embedding_model = embedding_info.get("model") or manifest.get("embedding_model", "unknown")
        
        faiss_type = manifest.get("faiss", {}).get("index_type") or manifest.get("faiss_type", "FlatIP")
        built_at = manifest.get("built_at_utc") or manifest.get("build_timestamp", "unknown")
        
        self._identity = IndexIdentity(
            domain=domain,
            glossary_version=glossary_version,
            index_version=index_version,
            manifest_hash=self._manifest_hash or "unknown",
            total_chunks=total_chunks,
            embedding_model=embedding_model,
            faiss_index_type=faiss_type,
            built_at_utc=built_at,
        )
    
    def get_identity(self) -> Optional[IndexIdentity]:
        """Get loaded index identity."""
        return self._identity
    
    def get_manifest_hash(self) -> Optional[str]:
        """Get the manifest hash of the loaded index."""
        return self._manifest_hash
    
    def get_manifest(self) -> Optional[Dict]:
        """Get the full manifest of the loaded index."""
        return self._manifest
    
    def is_loaded(self) -> bool:
        """Check if index is loaded."""
        return self._loaded
    
    def search(
        self,
        query: str,
        filters: RagSearchFilters,
        k: int = 10,
    ) -> Tuple[List[RagHit], Dict]:
        """
        Search the index.
        
        Returns:
            (hits, manifest) tuple
        """
        if not self._loaded:
            self.load()

        # Normalise DDA-level domain names to RAG index domain names.
        # The DDA returns canonical product names (e.g. "healthcare", "finance")
        # while the RAG index was built with shorter folder names ("hospital").
        _DOMAIN_ALIASES: dict[str, str] = {
            "healthcare": "hospital",
            "health":     "hospital",
            "hospital_management": "hospital",
            "finance":    "hospital",   # fallback until a finance index is built
            "ecommerce":  "hospital",   # fallback until an ecommerce index is built
            "e-commerce": "hospital",
            "generic":    "hospital",
        }

        domain = filters.domain
        if domain not in self._glossary.list_domains():
            domain = _DOMAIN_ALIASES.get(domain.lower(), domain)
        if domain not in self._glossary.list_domains():
            raise ValueError(f"Unknown domain: {domain}")
        
        # Normalize query
        norm_query, normalized_terms = normalize_text(query, domain, self._glossary)
        q_emb = self._model.encode([norm_query])
        faiss.normalize_L2(q_emb)
        
        # Search
        total_docs = len(self._chunks_df)
        search_k = min(max(k * 3, k), total_docs)
        distances, indices = self._index.search(q_emb.astype("float32"), search_k)
        
        hits: List[RagHit] = []
        for score, idx in zip(distances[0], indices[0]):
            row = self._chunks_df.iloc[idx]
            
            if not self._passes_filters(row, filters):
                continue
            
            # Handle both legacy (body) and versioned (text) column names
            body = row.get("body") or row.get("text", "")
            snippet = body[:260] if body else ""
            
            hit = RagHit(
                id=row.get("id") or row.get("chunk_id", ""),
                title=row["title"],
                score=float(score),
                domain=row["domain"],
                journey=row["journey"],
                persona=row["persona"],
                tags=row.get("tags", []),
                source=row.get("source", ""),
                snippet=snippet,
                normalized_terms_used=normalized_terms,
                glossary_version=row.get("glossary_version", ""),
                embedding_model=row.get("embedding_model", ""),
                content_hash=row.get("content_hash", ""),
                updated_at=row.get("updated_at"),
            )
            hits.append(hit)
            
            if len(hits) >= k:
                break
        
        return hits, self._manifest
    
    def _passes_filters(self, row: pd.Series, filters: RagSearchFilters) -> bool:
        """Check if row passes filters."""
        if row["domain"] != filters.domain:
            return False
        if filters.journey and row["journey"] != filters.journey:
            return False
        if filters.persona and row["persona"] != filters.persona:
            return False
        if filters.tags:
            row_tags = set(row.get("tags") or [])
            if not row_tags.intersection(set(filters.tags)):
                return False
        if filters.since and row.get("updated_at") and row["updated_at"] < filters.since:
            return False
        if filters.until and row.get("updated_at") and row["updated_at"] > filters.until:
            return False
        return True


# --------------------------------------------------------------------------
# Global singleton for backward compatibility
# --------------------------------------------------------------------------
_global_loader: Optional[RagIndexLoader] = None

# Cache pinned loaders so a single run that injects RAG at multiple nodes
# doesn't reload FAISS + parquet artifacts repeatedly.
_pinned_loaders: dict[str, RagIndexLoader] = {}
_pinned_lock = threading.Lock()
_PINNED_CACHE_MAX = 8


def _get_global_loader() -> RagIndexLoader:
    """Get or create global loader (legacy compatibility)."""
    global _global_loader
    if _global_loader is None:
        _global_loader = RagIndexLoader()
    return _global_loader


def _get_pinned_loader(pinned_manifest_hash: str) -> RagIndexLoader:
    pinned_manifest_hash = str(pinned_manifest_hash)
    with _pinned_lock:
        existing = _pinned_loaders.get(pinned_manifest_hash)
    if existing is not None:
        return existing

    # Load outside lock (FAISS/parquet IO can take time).
    loader = RagIndexLoader(pinned_manifest_hash=pinned_manifest_hash)
    loader.load()

    with _pinned_lock:
        # Double-check in case another thread populated it.
        existing2 = _pinned_loaders.get(pinned_manifest_hash)
        if existing2 is not None:
            return existing2

        if len(_pinned_loaders) >= _PINNED_CACHE_MAX:
            # Evict oldest inserted entry (insertion-ordered dict).
            oldest_key = next(iter(_pinned_loaders.keys()))
            _pinned_loaders.pop(oldest_key, None)
        _pinned_loaders[pinned_manifest_hash] = loader
        return loader


def load_artifacts() -> None:
    """Legacy function for loading artifacts."""
    loader = _get_global_loader()
    loader.load()


def is_ready() -> bool:
    """Check if RAG is ready."""
    try:
        loader = _get_global_loader()
        loader.load()
        return True
    except Exception:
        return False


def get_index_identity() -> Optional[Dict[str, Any]]:
    """Get loaded index identity (for /rag/ready endpoint)."""
    try:
        loader = _get_global_loader()
        loader.load()
        identity = loader.get_identity()
        return identity.to_dict() if identity else None
    except Exception:
        return None


def get_manifest_hash() -> Optional[str]:
    """Get manifest hash of loaded index (for run pinning)."""
    try:
        loader = _get_global_loader()
        loader.load()
        return loader.get_manifest_hash()
    except Exception:
        return None


def search(
    query: str,
    filters: RagSearchFilters,
    k: int = 10,
) -> Tuple[List[RagHit], Dict]:
    """
    Search the RAG index (legacy interface).
    
    For pinned searches, use RagIndexLoader directly.
    """
    loader = _get_global_loader()
    return loader.search(query, filters, k)


def search_with_pinned_index(
    query: str,
    filters: RagSearchFilters,
    k: int = 10,
    pinned_manifest_hash: Optional[str] = None,
) -> Tuple[List[RagHit], Dict, str]:
    """
    Search with optional pinned index version.
    
    Returns:
        (hits, manifest, actual_manifest_hash)
    
    If pinned_manifest_hash is provided, uses that specific index.
    Otherwise uses the default (latest) index.
    """
    if pinned_manifest_hash:
        loader = _get_pinned_loader(pinned_manifest_hash)
    else:
        loader = _get_global_loader()
    
    hits, manifest = loader.search(query, filters, k)
    return hits, manifest, loader.get_manifest_hash() or "unknown"
