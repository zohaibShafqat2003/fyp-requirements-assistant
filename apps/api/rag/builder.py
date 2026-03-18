"""
RAG FAISS Index Builder (Step 4: Offline Build Pipeline)

This module provides a complete offline build pipeline for creating
versioned, immutable FAISS indexes with comprehensive manifests.

Output Structure:
    /faiss_build/<domain>/<glossary_version>/<index_version>/
        vectors.faiss
        meta.parquet
        manifest.json
        manifest.sha256

Key Features:
- Deterministic builds (sorted chunks, stable IDs)
- Comprehensive manifests with provenance
- SHA-256 checksums for tamper-evidence
- Versioned, immutable outputs (never overwrite)
"""
from __future__ import annotations

import json
import hashlib
import subprocess
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, TypedDict

import pandas as pd
import faiss
import numpy as np

from .models import StoryDocRaw
from .glossary import load_hospital_glossary, normalize_text


# Default embedding model
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM = 384  # all-MiniLM-L6-v2 dimension


class ChunkInput(TypedDict):
    """Single chunk for embedding."""
    id: str
    chunk_id: str
    text: str
    body: str
    title: str
    domain: str
    journey: str
    persona: str
    tags: List[str]
    source: Optional[str]
    glossary_version: str
    content_hash: str


class BuildConfig(TypedDict):
    """Configuration for index build."""
    domain: str
    glossary_version: str
    index_version: str
    embedding_model: str
    embedding_dim: int
    normalize_embeddings: bool
    batch_size: int
    chunk_size: int
    chunk_overlap: int
    faiss_index_type: str
    faiss_params: Dict[str, Any]


class FileEntry(TypedDict):
    """File entry for manifest."""
    filename: str
    sha256: str
    bytes: int


class ManifestData(TypedDict):
    """Complete manifest structure."""
    schema_version: str
    domain: str
    glossary_version: str
    index_version: str
    built_at_utc: str
    embedding: Dict[str, Any]
    chunking: Dict[str, Any]
    faiss: Dict[str, Any]
    corpus: Dict[str, Any]
    files: Dict[str, FileEntry]
    build_fingerprint: Dict[str, Any]
    provenance: Dict[str, Any]


def compute_sha256_bytes(data: bytes) -> str:
    """Compute SHA-256 hash of bytes."""
    return hashlib.sha256(data).hexdigest()


def compute_sha256_file(filepath: Path) -> str:
    """Compute SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def get_git_sha() -> str:
    """Get current git commit SHA (or 'unknown' if not in git repo)."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            return result.stdout.strip()[:12]
    except Exception:
        pass
    return "unknown"


def compute_config_fingerprint(config: Dict[str, Any]) -> str:
    """Compute fingerprint of build config for reproducibility."""
    # Canonical JSON serialization
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"))
    return compute_sha256_bytes(canonical.encode("utf-8"))[:16]


class FaissIndexBuilder:
    """
    Offline FAISS index builder with versioning.
    
    Usage:
        builder = FaissIndexBuilder(
            domain="hospital",
            glossary_version="v1.2",
            index_version="20260128-001",
            build_dir=Path("/faiss_build"),
        )
        manifest_hash = builder.build(chunks)
    """
    
    def __init__(
        self,
        domain: str,
        glossary_version: str,
        index_version: str,
        build_dir: Path,
        embedding_model: str = EMBEDDING_MODEL_NAME,
        embedding_dim: int = EMBEDDING_DIM,
        batch_size: int = 64,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
        faiss_index_type: str = "FlatIP",
        faiss_params: Optional[Dict[str, Any]] = None,
    ):
        self.domain = domain
        self.glossary_version = glossary_version
        self.index_version = index_version
        self.embedding_model = embedding_model
        self.embedding_dim = embedding_dim
        self.batch_size = batch_size
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.faiss_index_type = faiss_index_type
        self.faiss_params = faiss_params or {"k_default": 10}
        
        # Versioned output directory (immutable path)
        self.output_dir = build_dir / domain / glossary_version / index_version
        
        # Build timestamp
        self.built_at = datetime.now(timezone.utc)
        
    def _get_output_paths(self) -> Dict[str, Path]:
        """Get all output file paths."""
        return {
            "vectors": self.output_dir / "vectors.faiss",
            "meta": self.output_dir / "meta.parquet",
            "manifest": self.output_dir / "manifest.json",
            "checksum": self.output_dir / "manifest.sha256",
        }
    
    def _validate_not_exists(self) -> None:
        """Ensure output doesn't already exist (immutable builds)."""
        paths = self._get_output_paths()
        if any(p.exists() for p in paths.values()):
            raise FileExistsError(
                f"Index already exists at {self.output_dir}. "
                "Use a new index_version for new builds."
            )
    
    def _embed_chunks(self, texts: List[str]) -> np.ndarray:
        """Embed texts using the embedding model."""
        from sentence_transformers import SentenceTransformer
        
        model = SentenceTransformer(self.embedding_model)
        embeddings = model.encode(
            texts,
            convert_to_numpy=True,
            batch_size=self.batch_size,
            show_progress_bar=True,
        )
        return embeddings.astype("float32")
    
    def _build_faiss_index(self, embeddings: np.ndarray) -> faiss.Index:
        """Build FAISS index from embeddings."""
        # Normalize for cosine similarity
        faiss.normalize_L2(embeddings)
        
        dim = embeddings.shape[1]
        
        if self.faiss_index_type == "FlatIP":
            index = faiss.IndexFlatIP(dim)
        elif self.faiss_index_type == "HNSW":
            # HNSW parameters
            M = self.faiss_params.get("M", 32)
            ef_construction = self.faiss_params.get("ef_construction", 200)
            index = faiss.IndexHNSWFlat(dim, M, faiss.METRIC_INNER_PRODUCT)
            index.hnsw.efConstruction = ef_construction
        elif self.faiss_index_type == "IVF":
            # IVF parameters
            nlist = self.faiss_params.get("nlist", 100)
            quantizer = faiss.IndexFlatIP(dim)
            index = faiss.IndexIVFFlat(quantizer, dim, nlist, faiss.METRIC_INNER_PRODUCT)
            index.train(embeddings)
        else:
            raise ValueError(f"Unknown index type: {self.faiss_index_type}")
        
        index.add(embeddings)
        return index
    
    def _build_manifest(
        self,
        chunks: List[ChunkInput],
        file_entries: Dict[str, FileEntry],
    ) -> ManifestData:
        """Build comprehensive manifest."""
        # Compute corpus identity
        corpus_hashes = sorted([c["content_hash"] for c in chunks])
        corpus_identity = compute_sha256_bytes(
            "|".join(corpus_hashes).encode("utf-8")
        )[:32]
        
        # Build config for fingerprinting
        build_config = {
            "embedding_model": self.embedding_model,
            "embedding_dim": self.embedding_dim,
            "normalize": True,
            "faiss_index_type": self.faiss_index_type,
            "faiss_params": self.faiss_params,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
        }
        
        manifest: ManifestData = {
            "schema_version": "rag-manifest/v1",
            "domain": self.domain,
            "glossary_version": self.glossary_version,
            "index_version": self.index_version,
            "built_at_utc": self.built_at.isoformat(),
            
            "embedding": {
                "model": self.embedding_model,
                "dims": self.embedding_dim,
                "normalize": True,
                "batch_size": self.batch_size,
            },
            
            "chunking": {
                "chunk_size": self.chunk_size,
                "overlap": self.chunk_overlap,
                "splitter": "story-level",  # Each story is a chunk
            },
            
            "faiss": {
                "index_type": self.faiss_index_type,
                "params": self.faiss_params,
            },
            
            "corpus": {
                "source_identity": corpus_identity,
                "total_chunks": len(chunks),
                "domains": list(set(c["domain"] for c in chunks)),
            },
            
            "files": file_entries,
            
            "build_fingerprint": {
                "git_sha": get_git_sha(),
                "config_fingerprint": compute_config_fingerprint(build_config),
            },
            
            "provenance": {
                "builder": "FaissIndexBuilder",
                "builder_version": "1.0.0",
                "command": f"build(domain={self.domain}, index_version={self.index_version})",
            },
        }
        
        return manifest
    
    def build(self, chunks: List[ChunkInput]) -> str:
        """
        Build FAISS index from chunks.
        
        Args:
            chunks: List of ChunkInput dicts with chunk_id, text, metadata
        
        Returns:
            rag_manifest_hash: SHA-256 of the manifest (use for pinning)
        
        Raises:
            FileExistsError: If index already exists (immutable)
            ValueError: If chunks are invalid
        """
        if not chunks:
            raise ValueError("No chunks provided")
        
        # Ensure immutability
        self._validate_not_exists()
        
        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Sort chunks by chunk_id for determinism
        sorted_chunks = sorted(chunks, key=lambda c: c["chunk_id"])
        texts = [c["text"] for c in sorted_chunks]
        
        # Step 1: Embed
        print(f"Embedding {len(texts)} chunks...")
        embeddings = self._embed_chunks(texts)
        
        # Step 2: Build FAISS index
        print("Building FAISS index...")
        index = self._build_faiss_index(embeddings)
        
        # Step 3: Save vectors.faiss
        paths = self._get_output_paths()
        faiss.write_index(index, str(paths["vectors"]))
        
        # Step 4: Save meta.parquet
        meta_df = pd.DataFrame([
            {
                "id": c["id"],
                "chunk_id": c["chunk_id"],
                "text": c["text"],
                "body": c["body"],
                "title": c["title"],
                "domain": c["domain"],
                "journey": c["journey"],
                "persona": c["persona"],
                "tags": c["tags"],
                "source": c["source"],
                "glossary_version": c["glossary_version"],
                "content_hash": c["content_hash"],
                "embedding_model": self.embedding_model,
                "embedding_dim": self.embedding_dim,
            }
            for c in sorted_chunks
        ])
        meta_df.to_parquet(paths["meta"], index=False)
        
        # Step 5: Compute file hashes
        vectors_hash = compute_sha256_file(paths["vectors"])
        vectors_bytes = paths["vectors"].stat().st_size
        
        meta_hash = compute_sha256_file(paths["meta"])
        meta_bytes = paths["meta"].stat().st_size
        
        file_entries: Dict[str, FileEntry] = {
            "vectors.faiss": {
                "filename": "vectors.faiss",
                "sha256": vectors_hash,
                "bytes": vectors_bytes,
            },
            "meta.parquet": {
                "filename": "meta.parquet",
                "sha256": meta_hash,
                "bytes": meta_bytes,
            },
        }
        
        # Step 6: Build and save manifest
        manifest = self._build_manifest(sorted_chunks, file_entries)
        
        # Write manifest first (without self-reference for final hash)
        manifest_json = json.dumps(manifest, sort_keys=True, indent=2)
        with open(paths["manifest"], "w", encoding="utf-8") as f:
            f.write(manifest_json)
        
        # Compute manifest hash from the written file
        manifest_hash = compute_sha256_file(paths["manifest"])
        manifest_bytes = len(manifest_json.encode("utf-8"))
        
        # Now add self-reference and rewrite
        manifest["files"]["manifest.json"] = {
            "filename": "manifest.json",
            "sha256": manifest_hash,
            "bytes": manifest_bytes,
        }
        
        # Re-serialize with self-reference
        manifest_json = json.dumps(manifest, sort_keys=True, indent=2)
        with open(paths["manifest"], "w", encoding="utf-8") as f:
            f.write(manifest_json)
        
        # Recompute hash of final manifest (this is the pin hash)
        manifest_hash = compute_sha256_file(paths["manifest"])
        
        # Step 7: Write checksum file with final hash
        with open(paths["checksum"], "w", encoding="utf-8") as f:
            f.write(f"{manifest_hash}  manifest.json\n")
        
        print(f"Index built successfully at {self.output_dir}")
        print(f"Manifest hash: {manifest_hash}")
        
        return manifest_hash


def load_stories_as_chunks(
    stories_path: Path,
    domain: str,
    glossary,
) -> List[ChunkInput]:
    """
    Load stories from JSONL and convert to chunks.
    
    This is a helper for the ingest pipeline.
    """
    from .models import StoryDocRaw
    
    chunks: List[ChunkInput] = []
    
    with open(stories_path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            if not line.strip():
                continue
            
            data = json.loads(line)
            story = StoryDocRaw(**data)
            
            # Normalize text
            normalized_body, _ = normalize_text(
                story.body,
                domain,
                glossary,
            )
            
            # Compute content hash
            story_domain = story.domain or domain
            key = "|".join([
                story_domain,
                story.journey,
                story.persona,
                story.title,
                story.body,
            ])
            content_hash = compute_sha256_bytes(key.encode("utf-8"))
            
            chunk: ChunkInput = {
                "id": story.id,
                "chunk_id": f"{domain}#{story.id}",
                "text": normalized_body,
                "body": normalized_body,
                "title": story.title,
                "domain": story_domain,
                "journey": story.journey,
                "persona": story.persona,
                "tags": story.tags or [],
                "source": story.source,
                "glossary_version": glossary.glossary_version,
                "content_hash": content_hash,
            }
            chunks.append(chunk)
    
    return chunks


def build_index_offline(
    domain: str = "hospital",
    glossary_version: str = "v1",
    index_version: Optional[str] = None,
    build_dir: Optional[Path] = None,
) -> str:
    """
    High-level function to build index offline.
    
    Args:
        domain: Domain name (e.g., "hospital")
        glossary_version: Version of the glossary used
        index_version: Unique version ID (defaults to timestamp)
        build_dir: Output directory (defaults to rag/build)
    
    Returns:
        rag_manifest_hash: Use this for run pinning
    """
    from .glossary import load_hospital_glossary
    
    # Defaults
    if index_version is None:
        index_version = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    
    if build_dir is None:
        build_dir = Path(__file__).parent / "build"
    
    # Load glossary
    glossary = load_hospital_glossary()
    glossary_version = glossary.glossary_version
    
    # Load stories
    data_dir = Path(__file__).parent / "data" / domain
    stories_path = data_dir / "stories.jsonl"
    
    if not stories_path.exists():
        raise FileNotFoundError(f"Stories file not found: {stories_path}")
    
    chunks = load_stories_as_chunks(stories_path, domain, glossary)
    
    if not chunks:
        raise ValueError(f"No chunks found for domain: {domain}")
    
    # Build
    builder = FaissIndexBuilder(
        domain=domain,
        glossary_version=glossary_version,
        index_version=index_version,
        build_dir=build_dir,
    )
    
    return builder.build(chunks)


if __name__ == "__main__":
    # CLI entry point for offline builds
    import argparse
    
    parser = argparse.ArgumentParser(description="Build FAISS index offline")
    parser.add_argument("--domain", default="hospital", help="Domain name")
    parser.add_argument("--version", help="Index version (default: timestamp)")
    parser.add_argument("--output", help="Output directory")
    
    args = parser.parse_args()
    
    build_dir = Path(args.output) if args.output else None
    
    manifest_hash = build_index_offline(
        domain=args.domain,
        index_version=args.version,
        build_dir=build_dir,
    )
    
    print(f"\nBuild complete!")
    print(f"Manifest hash (for pinning): {manifest_hash}")
