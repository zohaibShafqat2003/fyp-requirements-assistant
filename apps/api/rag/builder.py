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

# On Windows, importing pandas before torch can trigger intermittent
# c10.dll initialization failures. Preload torch first so sentence-transformers
# can initialize reliably during offline builds.
try:
    import torch  # type: ignore  # noqa: F401
except Exception:
    # Keep offline build importable; _embed_chunks handles strict/fallback logic.
    pass

import pandas as pd
import faiss
import numpy as np

from .glossary import load_domain_glossary, normalize_text


# Default embedding model
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM = 384  # all-MiniLM-L6-v2 dimension


class ChunkInput(TypedDict):
    """Single chunk for embedding."""
    id: str
    chunk_id: str
    text: str
    body: str
    original_title: str
    title: str
    domain: str
    journey: str
    persona: str
    keywords: List[str]
    business_object: str
    module: str
    capability_group: str
    tags: List[str]
    source: Optional[str]
    glossary_version: str
    content_hash: str
    source_quality: str
    schema_variant: str
    completeness_score: float
    indexable: bool
    quality_tier: str
    quality_weight: float
    ranking_penalty: float
    grounding_ready: bool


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


def compute_quality_tier(chunk: ChunkInput) -> str:
    """Derive quality tier if not explicitly provided."""
    tier = str(chunk.get("quality_tier", "")).strip().lower()
    if tier in {"gold", "silver"}:
        return tier
    if str(chunk.get("source_quality", "rich")).lower() == "thin":
        return "silver"
    if float(chunk.get("completeness_score", 1.0)) < 0.70:
        return "silver"
    return "gold"


def quality_weight_for_tier(tier: str) -> float:
    if tier == "silver":
        return 0.88
    return 1.00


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
        self.embedding_backend = "sentence-transformers"
        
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
        try:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(self.embedding_model)
            embeddings = model.encode(
                texts,
                convert_to_numpy=True,
                batch_size=self.batch_size,
                show_progress_bar=True,
            )
            self.embedding_backend = "sentence-transformers"
            return embeddings.astype("float32")
        except Exception as exc:
            # Deterministic fallback to keep offline build pipeline usable on hosts
            # where torch DLL initialization fails.
            print(
                "Warning: sentence-transformers unavailable; "
                f"using deterministic fallback embeddings ({exc})."
            )
            vectors = np.zeros((len(texts), self.embedding_dim), dtype="float32")
            for i, text in enumerate(texts):
                seed = int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], 16)
                rng = np.random.default_rng(seed)
                vectors[i] = rng.standard_normal(self.embedding_dim, dtype=np.float32)
            self.embedding_backend = "deterministic-fallback"
            return vectors
    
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
        
        by_quality_tier: Dict[str, int] = {"gold": 0, "silver": 0}
        by_source_quality: Dict[str, int] = {"rich": 0, "thin": 0}
        for c in chunks:
            tier = compute_quality_tier(c)
            by_quality_tier[tier] = by_quality_tier.get(tier, 0) + 1
            sq = str(c.get("source_quality", "rich")).lower()
            by_source_quality[sq] = by_source_quality.get(sq, 0) + 1

        completeness_values = [float(c.get("completeness_score", 1.0)) for c in chunks]
        avg_completeness = round(float(np.mean(completeness_values)), 6) if completeness_values else 0.0

        manifest: ManifestData = {
            "schema_version": "rag-manifest/v1",
            "domain": self.domain,
            "glossary_version": self.glossary_version,
            "index_version": self.index_version,
            "built_at_utc": self.built_at.isoformat(),
            
            "embedding": {
                "model": self.embedding_model,
                "backend": self.embedding_backend,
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
                "quality": {
                    "by_tier": by_quality_tier,
                    "by_source_quality": by_source_quality,
                    "avg_completeness_score": avg_completeness,
                },
            },

            "ranking": {
                "quality_weight_formula": "final_score = retrieval_score * quality_weight",
                "weights": {
                    "gold": 1.00,
                    "silver": 0.88,
                },
            },

            "grounding": {
                "evidence_contract": "story-level chunks with content_hash",
                "metadata_fields": [
                    "content_hash",
                    "quality_tier",
                    "quality_weight",
                    "grounding_ready",
                ],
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
                "original_title": c["original_title"],
                "title": c["title"],
                "domain": c["domain"],
                "journey": c["journey"],
                "persona": c["persona"],
                "keywords": c.get("keywords", []),
                "business_object": c.get("business_object", ""),
                "module": c.get("module", ""),
                "capability_group": c.get("capability_group", ""),
                "tags": c["tags"],
                "source": c["source"],
                "glossary_version": c["glossary_version"],
                "content_hash": c["content_hash"],
                "embedding_model": self.embedding_model,
                "embedding_dim": self.embedding_dim,
                "source_quality": c["source_quality"],
                "schema_variant": c["schema_variant"],
                "completeness_score": c["completeness_score"],
                "indexable": c["indexable"],
                "quality_tier": c["quality_tier"],
                "quality_weight": c["quality_weight"],
                "ranking_penalty": c["ranking_penalty"],
                "grounding_ready": c["grounding_ready"],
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
    chunks: List[ChunkInput] = []
    seen_chunk_ids: set[str] = set()
    seen_content_hashes: set[str] = set()
    duplicate_chunk_ids = 0
    duplicate_content = 0
    
    with open(stories_path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            if not line.strip():
                continue

            data = json.loads(line)
            story_id = str(data.get("id", "")).strip()
            if not story_id:
                continue

            story_domain = str(data.get("domain") or domain).strip().lower()
            story_journey = str(data.get("journey") or "general").strip()
            story_persona = str(data.get("persona") or "").strip()
            story_title = str(data.get("title") or "").strip()
            story_original_title = str(data.get("original_title") or story_title).strip()
            story_body_raw = str(data.get("body") or data.get("story") or "").strip()
            story_text = str(data.get("story_text") or data.get("story") or story_body_raw).strip()
            story_summary = str(data.get("summary") or "").strip()
            story_business_objective = str(data.get("business_objective") or "").strip()
            story_doc_kind = str(data.get("doc_kind") or "user_story").strip()

            story_tags = data.get("tags") or []
            story_keywords = data.get("keywords") or []
            if not isinstance(story_tags, list):
                story_tags = [str(story_tags)]
            if not isinstance(story_keywords, list):
                story_keywords = [str(story_keywords)]

            story_business_object = str(data.get("business_object") or "").strip()
            story_module = str(data.get("module") or "").strip()
            story_capability_group = str(data.get("capability_group") or "").strip()

            story_source = data.get("source")
            source_quality = str(data.get("source_quality") or "rich").strip().lower()
            schema_variant = str(data.get("schema_variant") or "canonical").strip().lower()
            completeness_score = float(data.get("completeness_score") or 1.0)
            indexable = bool(data.get("indexable", True))

            quality_tier = str(data.get("quality_tier") or "").strip().lower()
            if quality_tier not in {"gold", "silver"}:
                if source_quality == "thin" or completeness_score < 0.70:
                    quality_tier = "silver"
                else:
                    quality_tier = "gold"
            quality_weight = quality_weight_for_tier(quality_tier)
            ranking_penalty = round(1.0 - quality_weight, 6)
            grounding_ready = bool(indexable and bool(story_title) and bool(story_body_raw))

            # Enforce one-story-per-chunk minimum shape and skip malformed stories.
            if not all([story_id, story_domain, story_journey, story_persona, story_title]):
                continue

            normalized_body, normalized_terms = normalize_text(
                story_body_raw,
                domain,
                glossary,
            )

            if not story_keywords:
                story_keywords = normalized_terms[:12]

            compact_ac = data.get("acceptance_criteria") or []
            if not isinstance(compact_ac, list):
                compact_ac = [compact_ac]
            compact_flow = data.get("process_flow") or []
            if not isinstance(compact_flow, list):
                compact_flow = [compact_flow]

            ac_text = " | ".join(str(x).strip() for x in compact_ac if str(x).strip())
            flow_text = " | ".join(str(x).strip() for x in compact_flow if str(x).strip())
            keywords_text = " | ".join(str(k).strip() for k in story_keywords if str(k).strip())
            tags_text = " | ".join(str(t).strip() for t in story_tags if str(t).strip())
            role_signal = f"{story_persona} | {story_persona}" if story_persona else ""
            journey_signal = f"{story_journey} | {story_journey}" if story_journey else ""

            # Structured sections improve semantic separation for dense retrieval.
            text_sections = [
                "ORIGINAL TITLE:",
                story_original_title,
                "",
                "NORMALIZED TITLE:",
                story_title,
                "",
                "TITLE:",
                story_title,
                "",
                "ROLE:",
                story_persona,
                "",
                "ROLE_SIGNAL:",
                role_signal,
                "",
                "JOURNEY:",
                story_journey,
                "",
                "JOURNEY_SIGNAL:",
                journey_signal,
                "",
                "DOC_KIND:",
                story_doc_kind,
                "",
                "OBJECTIVE:",
                story_business_objective,
                "",
                "SUMMARY:",
                story_summary,
                "",
                "STORY:",
                story_text,
                "",
                "NORMALIZED_STORY:",
                normalized_body,
                "",
                "PROCESS FLOW:",
                flow_text,
                "",
                "ACCEPTANCE CRITERIA:",
                ac_text,
                "",
                "KEYWORDS:",
                keywords_text,
                "",
                "TAGS:",
                tags_text,
                "",
                "BUSINESS_OBJECT:",
                story_business_object,
                "",
                "MODULE:",
                story_module,
                "",
                "CAPABILITY_GROUP:",
                story_capability_group,
                "",
                "DOMAIN:",
                story_domain,
            ]
            enriched_text = "\n".join(str(s) for s in text_sections).strip()

            key = "|".join([
                story_domain,
                story_journey,
                story_persona,
                story_title,
                story_body_raw,
            ])
            content_hash = compute_sha256_bytes(key.encode("utf-8"))
            chunk_id = f"{domain}#{story_id}"

            if chunk_id in seen_chunk_ids:
                duplicate_chunk_ids += 1
                continue
            if content_hash in seen_content_hashes:
                duplicate_content += 1
                continue

            seen_chunk_ids.add(chunk_id)
            seen_content_hashes.add(content_hash)

            chunk: ChunkInput = {
                "id": story_id,
                "chunk_id": chunk_id,
                "text": enriched_text,
                "body": normalized_body,
                "original_title": story_original_title,
                "title": story_title,
                "domain": story_domain,
                "journey": story_journey,
                "persona": story_persona,
                "keywords": [str(k).strip() for k in story_keywords if str(k).strip()],
                "business_object": story_business_object,
                "module": story_module,
                "capability_group": story_capability_group,
                "tags": [str(t) for t in story_tags],
                "source": str(story_source) if story_source is not None else None,
                "glossary_version": glossary.glossary_version,
                "content_hash": content_hash,
                "source_quality": source_quality,
                "schema_variant": schema_variant,
                "completeness_score": completeness_score,
                "indexable": indexable,
                "quality_tier": quality_tier,
                "quality_weight": quality_weight,
                "ranking_penalty": ranking_penalty,
                "grounding_ready": grounding_ready,
            }
            chunks.append(chunk)

    if duplicate_chunk_ids or duplicate_content:
        print(
            f"Skipped duplicates while loading {stories_path.name} for {domain}: "
            f"duplicate_chunk_id={duplicate_chunk_ids}, duplicate_content={duplicate_content}"
        )
    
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
    # Defaults
    if index_version is None:
        index_version = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    
    if build_dir is None:
        build_dir = Path(__file__).parent / "build"
    
    # Load per-domain glossary
    glossary = load_domain_glossary(domain)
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
