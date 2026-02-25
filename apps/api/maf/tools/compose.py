from __future__ import annotations

import hashlib
import os
from importlib.metadata import version as _pkg_version
from typing import Any

import json
from pathlib import Path

from dda.models import DomainPack
from orchestrator.artifacts import store_artifact_bytes
from orchestrator.bundle_manifest import (
    FileEntry,
    Fingerprints,
    ManifestMeta,
    assert_manifest_checksums_consistent,
    build_checksums_txt,
    build_manifest_json,
)
from composer.stories import export_stories_json, export_stories_md
from composer.srs import compose_srs
from composer.traceability import export_traceability_csv
from composer.api_spec import compose_api_spec
from composer.trace_log import build_trace_jsonl
from composer.models import Artifact
from composer.bundle import build_zip_bundle

from db import repo
from db.models import RunDB
from maf.tools.trace_bridge import tool_trace
from maf.state.contracts import ArtifactRef, RagHits
from maf.state.hashing import compute_prompts_version, compute_rules_version, compute_workflow_version
from maf.workflow import get_workflow_descriptor
from orchestrator.state import ContextPack as OrchestratorContextPack, StorySet as OrchestratorStorySet
from schemas import Story as StoryModel
from validate.models import QualityReport, GapReport


def _canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(
        obj,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
        indent=2,
    ).encode("utf-8")


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _pinned_run_config(config_json: dict[str, Any]) -> dict[str, Any]:
    """Legacy helper kept for backward-compat. build_run_config() is preferred."""
    provider = config_json.get("provider")
    model_id = config_json.get("model_id")
    seed = config_json.get("seed")
    temperature = config_json.get("temperature")
    if temperature is None:
        temperature = config_json.get("temp")

    provider_s = str(provider).strip() if provider is not None else ""
    model_id_s = str(model_id).strip() if model_id is not None else ""
    if not provider_s:
        provider_s = "local"
    if not model_id_s:
        model_id_s = "local-stub"

    try:
        seed_i = int(seed) if seed is not None else 0
    except Exception:
        seed_i = 0

    try:
        temp_f = float(temperature) if temperature is not None else 0.0
    except Exception:
        temp_f = 0.0

    return {
        "provider": provider_s,
        "model_id": model_id_s,
        "seed": seed_i,
        "temperature": temp_f,
    }


def _get_env_with_fallback(*names: str) -> str:
    """Return the first non-empty env var value from the list, or ''."""
    for name in names:
        v = (os.getenv(name) or "").strip()
        if v:
            return v
    return ""


def _compute_middleware_version() -> str:
    """Return a 16-char SHA-256 fingerprint of AF middleware source files."""
    middleware_dir = _api_root() / "af" / "middleware"
    h = hashlib.sha256()
    for fname in sorted(["quality_gate.py", "__init__.py"]):
        p = middleware_dir / fname
        try:
            h.update(p.read_bytes())
        except FileNotFoundError:
            pass
    return h.hexdigest()[:16]


def build_run_config() -> dict[str, Any]:
    """Phase G — Build run_config deterministically from env variables.

    Reads from AF-prefixed env vars first, falls back to the project-wide
    equivalents that are already set in .env:

      AF_MODEL_PROVIDER  → MODEL_PROVIDER
      AF_MODEL_ID        → GEMINI_MODEL_ID | OPENAI_MODEL_ID
      AF_SEED            → ORCHESTRATOR_SEED
      AF_TEMPERATURE     → LLM_TEMPERATURE

    Fails fast (RuntimeError) if any required value is absent after all
    fallbacks are exhausted.  Also embeds agent_framework_version and a
    middleware source fingerprint so every bundle is self-describing.
    """
    def _req(*names: str) -> str:
        v = _get_env_with_fallback(*names)
        if not v:
            raise RuntimeError(
                f"manifest.run_config missing required env — tried: {', '.join(names)}"
            )
        return v

    provider = _req("AF_MODEL_PROVIDER", "MODEL_PROVIDER")
    model_id = _req("AF_MODEL_ID", "GEMINI_MODEL_ID", "OPENAI_MODEL_ID")

    seed_s = _get_env_with_fallback("AF_SEED", "ORCHESTRATOR_SEED")
    if not seed_s:
        raise RuntimeError(
            "manifest.run_config missing required env — tried: AF_SEED, ORCHESTRATOR_SEED"
        )
    try:
        seed_i = int(seed_s)
    except ValueError:
        seed_i = 0

    temp_s = _get_env_with_fallback("AF_TEMPERATURE", "LLM_TEMPERATURE")
    if not temp_s:
        raise RuntimeError(
            "manifest.run_config missing required env — tried: AF_TEMPERATURE, LLM_TEMPERATURE"
        )
    try:
        temp_f = float(temp_s)
    except ValueError:
        temp_f = 0.0

    af_ver = "unknown"
    for _dist in ("agent-framework", "agent-framework-core", "agent-framework-runtime"):
        try:
            _v = _pkg_version(_dist)
            if _v:
                af_ver = str(_v)
                break
        except Exception:
            continue

    mw_ver = _compute_middleware_version()

    return {
        "provider": provider,
        "model_id": model_id,
        "seed": seed_i,
        "temperature": temp_f,
        "agent_framework_version": af_ver,
        "middleware_version": mw_ver,
    }


def _repo_root() -> Path:
    # apps/api/maf/tools/compose.py -> tools -> maf -> api -> apps -> repo root
    return Path(__file__).resolve().parents[4]


def _api_root() -> Path:
    # apps/api/maf/tools/compose.py -> tools -> maf -> api
    return Path(__file__).resolve().parents[2]


def _compute_prompts_version_safe() -> str | None:
    try:
        prompts_dir = _api_root() / "prompts" / "v1"
        return compute_prompts_version(prompts_dir)
    except Exception:
        return None


def _compute_rules_version_safe(*, thresholds: dict[str, Any]) -> str | None:
    try:
        rules_md = _repo_root() / "RULES.md"
        api_root = _api_root()
        domain_catalogs = {
            "validate_ambiguity_py": api_root / "validate" / "ambiguity.py",
            "validate_rules_py": api_root / "validate" / "rules.py",
        }
        return compute_rules_version(rules_md, thresholds=thresholds, domain_catalogs=domain_catalogs)
    except Exception:
        return None


def _slim_rag_hits(rag_hits: RagHits | None) -> dict[str, Any]:
    if rag_hits is None:
        return {"query": "", "k": 0, "hits": []}
    return rag_hits.model_dump()


def _to_orchestrator_context_pack(context_pack: dict[str, Any]) -> OrchestratorContextPack:
    # ContextPackMaf extends the orchestrator shape; we project to the composer/orchestrator contract.
    return OrchestratorContextPack(
        domain=str(context_pack.get("domain") or "generic"),
        main_goals=list(context_pack.get("main_goals") or []),
        key_personas=list(context_pack.get("key_personas") or []),
        core_journeys=list(context_pack.get("core_journeys") or []),
        risks=list(context_pack.get("risks") or []),
        assumptions=list(context_pack.get("assumptions") or []),
        version=int(context_pack.get("version") or 1),
    )


def _normalize_story_dict(s: dict[str, Any]) -> dict[str, Any]:
    """Add defaults for required Story fields that AF agents may omit."""
    d = dict(s)
    if not d.get("flow"):
        d["flow"] = []
    if not d.get("journey"):
        d["journey"] = d.get("title") or "default"
    if not d.get("persona"):
        d["persona"] = "user"
    if not d.get("objective"):
        d["objective"] = d.get("story") or d.get("title") or "achieve goal"
    if not d.get("ac"):
        d["ac"] = []
    if not d.get("tags"):
        d["tags"] = []
    return d


def _to_orchestrator_story_set(stories: list[dict[str, Any]]) -> OrchestratorStorySet:
    models = [StoryModel(**_normalize_story_dict(s)) for s in stories]
    return OrchestratorStorySet(stories=models, version=1)


def _coerce_quality_report(d: dict[str, Any]) -> dict[str, Any]:
    """Normalise a quality_report dict that may use LLM-generated key aliases.

    The native validator produces:
      story_scores, global_summary, ambiguity_findings, recommendations

    The AF LLM may produce any of:
      story_results, story_quality, stories          → story_scores
      overall_summary, summary, quality_summary      → global_summary
    """
    out = dict(d)

    # Normalise story_scores
    if "story_scores" not in out:
        for alias in ("story_results", "story_quality", "stories",
                      "story_evaluations", "evaluations"):
            if alias in out:
                out["story_scores"] = out.pop(alias)
                break
    if "story_scores" not in out:
        out["story_scores"] = []

    # Normalise global_summary
    if "global_summary" not in out:
        for alias in ("overall_summary", "summary", "quality_summary",
                      "global", "aggregate"):
            if alias in out:
                out["global_summary"] = out.pop(alias)
                break
    if "global_summary" not in out or not isinstance(out["global_summary"], dict):
        out["global_summary"] = {
            "avg_invest": 0.0,
            "avg_iso": 0.0,
            "status": "warn",
            "thresholds_met": False,
        }

    # Ensure required global_summary sub-fields exist
    gs = dict(out["global_summary"])
    gs.setdefault("avg_invest", 0.0)
    gs.setdefault("avg_iso", 0.0)
    gs.setdefault("status", "warn")
    gs.setdefault("thresholds_met", False)
    out["global_summary"] = gs

    out.setdefault("ambiguity_findings", [])
    out.setdefault("recommendations", [])
    return out


def _coerce_gap_report(d: dict[str, Any]) -> dict[str, Any]:
    """Normalise a gap_report dict that may use LLM-generated key aliases.

    The native validator produces:
      dedupe: {merges, clusters},  coverage: {summary, gaps}

    The AF LLM may omit or rename these sub-keys.
    """
    out = dict(d)

    # Normalise dedupe
    if "dedupe" not in out or not isinstance(out.get("dedupe"), dict):
        # Maybe the LLM put merges/clusters at the top level
        merges = out.pop("merges", [])
        clusters = out.pop("clusters", [])
        out["dedupe"] = {"merges": merges, "clusters": clusters}
    dedup = dict(out["dedupe"])
    dedup.setdefault("merges", [])
    dedup.setdefault("clusters", [])
    out["dedupe"] = dedup

    # Normalise coverage
    if "coverage" not in out or not isinstance(out.get("coverage"), dict):
        out["coverage"] = {}
    cov = dict(out["coverage"])
    if "summary" not in cov or not isinstance(cov.get("summary"), dict):
        cov["summary"] = {}
    cov.setdefault("gaps", [])
    out["coverage"] = cov

    return out


def _trace_jsonl_from_db(*, db: Any, run_id: str) -> bytes:
    events = repo.get_trace_events(db, run_id)
    records: list[dict[str, Any]] = []
    for e in events:
        records.append(
            {
                "idx": int(e.idx),
                "ts": (e.ts.isoformat() if getattr(e, "ts", None) is not None else None),
                "agent": e.agent,
                "type": e.type,
                "data": e.data_json,
                # Include replay-grade fields if present
                "tool_calls": e.tool_calls,
                "latency_ms": e.latency_ms,
                "node_id": e.node_id,
            }
        )
    return build_trace_jsonl(records)


async def _compose_bundle_impl(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    state: dict[str, Any],
) -> dict[str, Any]:
    brief = state.get("brief") or {}
    domain_pack_dict = state.get("domain_pack") or {}
    context_pack_dict = state.get("context_pack") or {}
    stories = list(state.get("stories") or [])
    quality_report_dict = state.get("quality_report") or {}
    gap_report_dict = state.get("gap_report") or {}

    rag_hits = state.get("rag_hits")
    if rag_hits is not None and not isinstance(rag_hits, RagHits):
        rag_hits = RagHits.model_validate(rag_hits)

    pins = state.get("pins") or {}

    maf_meta = {
        "best_effort": bool(state.get("best_effort") or False),
        "iter_no": int(state.get("iter_no") or 0),
        "quality_score": (
            state.get("quality_score") if state.get("quality_score") is not None else None
        ),
        "quality_score_prev": (
            state.get("quality_score_prev") if state.get("quality_score_prev") is not None else None
        ),
        "quality_score_scale": "normalized_0_1",
        "quality_score_raw_max": 11.0,
        "quality_score_formula": "(avg_invest[0..6] + avg_iso[0..5]) / 11",
        "loop_history": list(state.get("loop_history") or []),
        "run_warnings": list(state.get("run_warnings") or []),
        "routing": (state.get("routing") or None),
    }

    # Build models for composer
    domain_pack = DomainPack(**domain_pack_dict) if domain_pack_dict else DomainPack(
        domain="unknown",
        confidence=0.0,
        rationale="missing",
        evidence=[],
        journey=None,
        ontology_ref=None,
        version=1,
    )

    ctx = _to_orchestrator_context_pack(context_pack_dict)
    story_set = _to_orchestrator_story_set(stories)

    _qr_dict = _coerce_quality_report(dict(quality_report_dict)) if quality_report_dict else {
        "story_scores": [],
        "global_summary": {
            "avg_invest": 0.0,
            "avg_iso": 0.0,
            "status": "warn",
            "thresholds_met": False,
        },
        "ambiguity_findings": [],
        "recommendations": [],
    }
    quality = QualityReport(**_qr_dict)

    _gr_dict = _coerce_gap_report(dict(gap_report_dict)) if gap_report_dict else {
        "dedupe": {"merges": [], "clusters": []},
        "coverage": {"summary": {}, "gaps": []},
    }
    gaps = GapReport(**_gr_dict)

    # Core JSON artifacts (canonical)
    artifacts_bytes: dict[str, tuple[str, str, bytes]] = {}

    artifacts_bytes["brief.json"] = (
        "brief_json",
        "application/json",
        _canonical_json_bytes(brief),
    )
    artifacts_bytes["domain_pack.json"] = (
        "domain_pack_json",
        "application/json",
        _canonical_json_bytes(domain_pack_dict),
    )
    artifacts_bytes["rag_hits.json"] = (
        "rag_hits_json",
        "application/json",
        _canonical_json_bytes(_slim_rag_hits(rag_hits)),
    )
    artifacts_bytes["context_pack.json"] = (
        "context_pack_json",
        "application/json",
        _canonical_json_bytes(context_pack_dict),
    )

    # Stories + docs via existing composer tools
    stories_json = export_stories_json(story_set)
    stories_md = export_stories_md(story_set)
    srs_md = compose_srs(context_pack=ctx, story_set=story_set, quality_report=quality)
    trace_csv = export_traceability_csv(story_set)
    api_spec_md = compose_api_spec(story_set)

    artifacts_bytes["stories.json"] = ("stories_json", "application/json", stories_json)
    artifacts_bytes["stories.md"] = ("stories_md", "text/markdown; charset=utf-8", stories_md)
    artifacts_bytes["srs.md"] = ("srs_md", "text/markdown; charset=utf-8", srs_md)
    artifacts_bytes["traceability.csv"] = (
        "traceability_csv",
        "text/csv; charset=utf-8",
        trace_csv,
    )
    artifacts_bytes["api_spec.md"] = (
        "api_spec_md",
        "text/markdown; charset=utf-8",
        api_spec_md,
    )

    artifacts_bytes["quality_report.json"] = (
        "quality_report_json",
        "application/json",
        _canonical_json_bytes(quality_report_dict),
    )
    artifacts_bytes["gap_report.json"] = (
        "gap_report_json",
        "application/json",
        _canonical_json_bytes(gap_report_dict),
    )

    # Trace JSONL sourced from persisted DB trace events
    trace_jsonl = _trace_jsonl_from_db(db=db, run_id=run_id)
    artifacts_bytes["trace.jsonl"] = (
        "trace_jsonl",
        "application/x-ndjson",
        trace_jsonl,
    )

    # Build bundle.zip from the same canonical bytes
    composer_artifacts: dict[str, Artifact] = {}
    for filename, (_kind, content_type, data) in artifacts_bytes.items():
        composer_artifacts[filename] = Artifact(
            name=filename,
            content_type=content_type,
            data=data,
        )

    zip_bytes = build_zip_bundle(artifacts=composer_artifacts, manifest_bytes=b"")
    artifacts_bytes["bundle.zip"] = ("bundle_zip", "application/zip", zip_bytes)

    # Upload and track (best-effort: do not fail the run if storage fails)
    uploaded: list[FileEntry] = []
    refs: list[ArtifactRef] = []
    storage_errors: list[dict[str, Any]] = []

    def _try_store(*, kind: str, filename: str, data: bytes, content_type: str) -> dict[str, Any] | None:
        try:
            return store_artifact_bytes(
                db=db,
                run_id=run_id,
                kind=kind,
                filename=filename,
                data=data,
                content_type=content_type,
            )
        except Exception as exc:  # noqa: BLE001
            storage_errors.append(
                {
                    "kind": kind,
                    "filename": filename,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
            return None

    for filename in sorted(artifacts_bytes.keys()):
        kind, content_type, data = artifacts_bytes[filename]
        meta = _try_store(kind=kind, filename=filename, data=data, content_type=content_type)
        if not meta:
            continue

        uploaded.append(
            FileEntry(
                name=meta["name"],
                kind=meta["kind"],
                storage_key=meta["storage_key"],
                content_type=meta["content_type"],
                bytes=meta["bytes"],
                sha256=meta["sha256"],
            )
        )
        refs.append(
            ArtifactRef(
                kind=kind,
                filename=filename,
                storage_key=meta["storage_key"],
                sha256=meta["sha256"],
                content_type=meta["content_type"],
                size_bytes=meta["bytes"],
            )
        )

    run_record = db.get(RunDB, run_id)
    config_json = (getattr(run_record, "config_json", None) if run_record else None) or {}
    if not isinstance(config_json, dict):
        config_json = {}

    # Phase 9 provenance
    rag_manifest_hash = (
        (pins.get("rag_manifest_hash") if isinstance(pins, dict) else None)
        or (getattr(run_record, "rag_manifest_hash", None) if run_record else None)
    )

    workflow_descriptor = get_workflow_descriptor()
    workflow_version = compute_workflow_version(workflow_descriptor)

    prompts_version = _compute_prompts_version_safe() or (
        getattr(run_record, "prompts_hash", None) if run_record else None
    )

    thresholds = config_json.get("thresholds") if isinstance(config_json.get("thresholds"), dict) else {}
    rules_version = _compute_rules_version_safe(thresholds=thresholds) or (
        getattr(run_record, "rules_version", None) if run_record else None
    )

    run_config = build_run_config()
    # Phase G G1.3: manifest cannot be written with an empty run_config.
    if not run_config:
        raise RuntimeError("manifest.run_config must be non-null — check env vars")

    fingerprints = Fingerprints(
        config_fingerprint=getattr(run_record, "config_fingerprint", None) if run_record else None,
        rules_version=rules_version,
        glossary_version=getattr(run_record, "glossary_version", None) if run_record else None,
        index_version=getattr(run_record, "index_version", None) if run_record else None,
        prompts_hash=getattr(run_record, "prompts_hash", None) if run_record else None,
        rag_manifest_hash=str(rag_manifest_hash) if rag_manifest_hash else None,
        workflow_version=str(workflow_version) if workflow_version else None,
        prompts_version=str(prompts_version) if prompts_version else None,
    )

    manifest_meta = ManifestMeta(
        session_id=session_id,
        run_id=run_id,
        bundle_version=getattr(run_record, "bundle_version", 1) if run_record else 1,
        domain=str(domain_pack.domain),
        summary=f"Generated {len(stories)} stories",
        timezone="UTC",
        generated_at_utc=None,
        fingerprints=fingerprints,
        maf=maf_meta,
        rag_manifest_hash=str(rag_manifest_hash) if rag_manifest_hash else None,
        workflow_version=str(workflow_version) if workflow_version else None,
        prompts_version=str(prompts_version) if prompts_version else None,
        rules_version=str(rules_version) if rules_version else None,
        run_config=run_config,
    )

    # Upload manifest before checksums so checksums.txt can include manifest.json too.
    # NOTE: We include manifest.json + checksums.txt in manifest.files[] as
    # self-excluded placeholders to keep the manifest self-describing
    # without introducing circular hashing dependencies.
    manifest_files = [
        *uploaded,
        {
            "name": "manifest.json",
            "kind": "manifest_json",
            "content_type": "application/json",
            "self_excluded": True,
        },
        {
            "name": "checksums.txt",
            "kind": "checksums_txt",
            "content_type": "text/plain; charset=utf-8",
            "self_excluded": True,
        },
    ]
    manifest_bytes = build_manifest_json(manifest_meta, manifest_files)
    manifest_upload = _try_store(
        kind="manifest_json",
        filename="manifest.json",
        data=manifest_bytes,
        content_type="application/json",
    )

    if manifest_upload:
        uploaded.append(
            FileEntry(
                name=manifest_upload["name"],
                kind=manifest_upload["kind"],
                storage_key=manifest_upload["storage_key"],
                content_type=manifest_upload["content_type"],
                bytes=manifest_upload["bytes"],
                sha256=manifest_upload["sha256"],
            )
        )
        refs.append(
            ArtifactRef(
                kind="manifest_json",
                filename="manifest.json",
                storage_key=manifest_upload["storage_key"],
                sha256=manifest_upload["sha256"],
                content_type=manifest_upload["content_type"],
                size_bytes=manifest_upload["bytes"],
            )
        )

    # Build and upload checksums (includes all uploaded artifacts except checksums.txt itself).
    checksums_bytes = build_checksums_txt(uploaded)

    # Phase G G2.3: assert manifest files[] matches checksums exactly.
    _manifest_dict = json.loads(manifest_bytes.decode("utf-8"))
    assert_manifest_checksums_consistent(_manifest_dict, checksums_bytes.decode("utf-8"))

    checksums_meta = _try_store(
        kind="checksums_txt",
        filename="checksums.txt",
        data=checksums_bytes,
        content_type="text/plain; charset=utf-8",
    )
    if checksums_meta:
        refs.append(
            ArtifactRef(
                kind="checksums_txt",
                filename="checksums.txt",
                storage_key=checksums_meta["storage_key"],
                sha256=checksums_meta["sha256"],
                content_type=checksums_meta["content_type"],
                size_bytes=checksums_meta["bytes"],
            )
        )

    return {
        "artifacts": [r.model_dump() for r in refs],
        "counts": {"artifacts": len(refs), "stories": len(stories)},
        "pins": pins,
        "storage_errors": storage_errors,
    }


async def tool_compose_bundle(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    state: dict[str, Any],
) -> dict[str, Any]:
    """Compose + store bundle artifacts, returning ArtifactRefs for RunState."""

    context_pack_dict = state.get("context_pack") or {}
    stories = list(state.get("stories") or [])
    quality_report_dict = state.get("quality_report") or {}
    gap_report_dict = state.get("gap_report") or {}

    args = {
        "has_context_pack": bool(context_pack_dict),
        "story_count": len(stories),
        "has_quality": bool(quality_report_dict),
        "has_gaps": bool(gap_report_dict),
    }

    async def _call() -> dict[str, Any]:
        return await _compose_bundle_impl(
            db=db,
            session_id=session_id,
            run_id=run_id,
            node_id=node_id,
            state=state,
        )

    def _out_summary(res: dict[str, Any]) -> dict[str, Any]:
        counts = res.get("counts") or {}
        return {
            "artifacts": counts.get("artifacts"),
            "stories": counts.get("stories"),
        }

    return await tool_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=node_id,
        tool_name="tool_compose_bundle",
        tool_args=args,
        input_summary={
            "story_count": len(stories),
            "has_context_pack": bool(context_pack_dict),
        },
        call=_call,
        output_summary_fn=_out_summary,
    )
