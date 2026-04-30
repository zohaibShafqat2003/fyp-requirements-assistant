# -*- coding: utf-8 -*-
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

from composer.traceability import export_traceability_csv, build_traceability_summary

from composer.api_spec import compose_api_spec

from composer.uiux_spec import compose_uiux_spec

from composer.devplan_spec import compose_devplan_spec
from composer.leaddev_engineering_spec import compose_leaddev_engineering_spec

from composer.gap_report import compose_gap_report

from composer.trace_log import build_trace_jsonl
from composer.document_export import export_document_variants
from composer.artifact_audit import audit_required_artifact_formats

from composer.models import Artifact

from composer.bundle import build_zip_bundle



from db import repo

from db.models import RunDB

from maf.tools.trace_bridge import tool_trace

from maf.state.contracts import ArtifactRef, RagHits

from maf.state.hashing import compute_prompts_version, compute_rules_version, compute_workflow_version

from maf.workflow import get_workflow_descriptor
from maf.utils.nfr_quarantine import quarantine_nfr_like_stories, merge_dedupe_derived_nfrs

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



def _artifact_kind_from_name(name: str) -> str:

    kind = str(name or "").strip().lower().replace(".", "_").replace("-", "_")
    while "__" in kind:
        kind = kind.replace("__", "_")
    return kind or "artifact"



def _add_artifact_bytes(
    artifacts_bytes: dict[str, tuple[str, str, bytes]],
    *,
    name: str,
    content_type: str,
    data: bytes,
    kind: str | None = None,
) -> None:

    artifact_kind = kind if kind else _artifact_kind_from_name(name)
    artifacts_bytes[name] = (artifact_kind, content_type, data)



def _add_document_variants(
    artifacts_bytes: dict[str, tuple[str, str, bytes]],
    *,
    base_name: str,
    markdown_bytes: bytes,
    title: str,
    include_markdown: bool = False,
) -> None:

    variants = export_document_variants(
        base_name=base_name,
        markdown_bytes=markdown_bytes,
        title=title,
        include_markdown=include_markdown,
    )
    for filename, (data, content_type) in variants.items():
        _add_artifact_bytes(
            artifacts_bytes,
            name=filename,
            content_type=content_type,
            data=data,
        )



def _is_strict_artifact_format_audit_enabled() -> bool:

    return os.getenv("MAF_STRICT_ARTIFACT_FORMAT_AUDIT", "0").strip() == "1"



def _enforce_artifact_format_audit(
    *,
    audit_result: dict[str, Any],
    strict_enabled: bool,
) -> None:

    if strict_enabled and audit_result.get("status") != "pass":
        raise RuntimeError(
            f"Sprint10 artifact format audit failed: {audit_result}"
        )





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


def _build_evidence_map(
    *,
    stories: list[dict[str, Any]],
    uiux_pack: dict[str, Any] | None,
    dev_plan: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build a compact story-centric evidence map for artifact export."""
    _ui = uiux_pack or {}
    _dp = dev_plan or {}
    screens = list(_ui.get("screens") or [])
    endpoints = list(_dp.get("api_endpoints") or _dp.get("endpoints") or [])

    sid_to_screens: dict[str, list[dict[str, Any]]] = {}
    for sc in screens:
        for sid in list(sc.get("derived_from_story_ids") or []):
            sid_to_screens.setdefault(str(sid), []).append(sc)

    sid_to_endpoints: dict[str, list[dict[str, Any]]] = {}
    for ep in endpoints:
        for sid in list(ep.get("derived_from_story_ids") or []):
            sid_to_endpoints.setdefault(str(sid), []).append(ep)

    story_rows: list[dict[str, Any]] = []
    for s in stories:
        sid = str(s.get("id") or "").strip()
        story_evidence = list(s.get("evidence_ids") or (s.get("links") or {}).get("rag_hit_ids") or [])
        sc_rows = sid_to_screens.get(sid, [])
        ep_rows = sid_to_endpoints.get(sid, [])
        screen_evidence = sorted({
            str(eid) for sc in sc_rows for eid in (sc.get("evidence_ids") or []) if str(eid).strip()
        })
        endpoint_evidence = sorted({
            str(eid) for ep in ep_rows for eid in (ep.get("evidence_ids") or []) if str(eid).strip()
        })
        evidence_ids = sorted({
            *(str(e) for e in story_evidence if str(e).strip()),
            *screen_evidence,
            *endpoint_evidence,
        })
        grounding_status = str(s.get("grounding_status") or "").strip().lower()
        if grounding_status not in {"supported", "unverified", "unsupported"}:
            grounding_status = "supported" if evidence_ids else "unverified"
        story_rows.append(
            {
                "story_id": sid,
                "evidence_ids": evidence_ids,
                "grounding_status": grounding_status,
                "screen_ids": sorted({str(sc.get("screen_id") or "") for sc in sc_rows if sc.get("screen_id")}),
                "endpoint_ids": sorted({str(ep.get("endpoint_id") or "") for ep in ep_rows if ep.get("endpoint_id")}),
            }
        )

    total = len(story_rows)
    linked = sum(1 for r in story_rows if r["evidence_ids"])
    return {
        "stories": story_rows,
        "summary": {
            "total_stories": total,
            "evidence_linked_stories": linked,
            "evidence_coverage_pct": round((linked / total) * 100.0, 1) if total else 0.0,
        },
    }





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

    # `story` is the "As a <persona>, I want to..." narrative — required by StoryModel.

    # If the LLM omitted it, synthesise a minimal one from title so Pydantic doesn't crash.

    if not d.get("story"):

        title = d.get("title") or ""

        persona = d.get("persona") or "user"

        d["story"] = f"As a {persona}, I want to {title.lower().rstrip('.')}." if title else "As a user, I want to achieve this goal."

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





def _default_invest() -> dict[str, Any]:

    return {"independent": 0.0, "negotiable": 0.0, "valuable": 0.0,

            "estimable": 0.0, "small": 0.0, "testable": 0.0, "total_invest": 0.0}





def _default_iso() -> dict[str, Any]:

    return {"necessary": 0.0, "unambiguous": 0.0, "verifiable": 0.0,

            "achievable": 0.0, "traceable": 0.0, "total_iso": 0.0}





def _canon_title(t: str) -> str:

    """Lowercase + collapse whitespace for fuzzy title matching."""

    return " ".join(t.lower().strip().split())





def _coerce_story_score(

    item: Any,

    idx: int,

    by_id: dict[str, str],

    by_title: dict[str, str],

    warnings: list[str],

) -> dict[str, Any] | None:

    """Coerce a single story_scores entry into StoryQuality shape.



    The LLM sometimes returns raw story objects ({ac, title, ...}) instead of

    proper quality records ({story_id, invest, iso, ...}).  This helper

    normalises whatever it receives or returns None to skip the entry.



    Args:

        by_id:    story_id -> story_id  (identity map for fast membership check)

        by_title: canon(title) -> story_id  (for title-based matching)

        warnings: mutable list; warnings are appended here for observability.

    """

    if not isinstance(item, dict):

        return None



    out = dict(item)

    resolved_via = "present"  # track how story_id was resolved



    # ── story_id ─────────────────────────────────────────────────────

    if "story_id" in out:

        sid = str(out["story_id"])

        # Validate it actually exists in the known story set (if we have one)

        if by_id and sid not in by_id:

            # Try to match by title in case the LLM hallucinated a different id

            canon = _canon_title(sid)

            if canon in by_title:

                real_id = by_title[canon]

                warnings.append(

                    f"validator_schema_drift: story_id '{sid}' not in stories list; "

                    f"re-mapped to '{real_id}' via title match"

                )

                out["story_id"] = real_id

                resolved_via = "title_remap"

            # else: keep as-is, may be a new id generated by validator — not fatal

    else:

        # story_id is entirely missing — try common aliases

        for alias in ("id", "storyId", "story_name"):

            if alias in out:

                candidate = str(out.pop(alias))

                if by_id and candidate in by_id:

                    out["story_id"] = candidate

                    resolved_via = f"alias:{alias}"

                else:

                    out["story_id"] = candidate

                    resolved_via = f"alias:{alias}"

                break

        else:

            # Try matching by title field

            raw_title = str(out.get("title") or "")

            if raw_title and by_title:

                canon = _canon_title(raw_title)

                if canon in by_title:

                    out["story_id"] = by_title[canon]

                    resolved_via = "title_lookup"

                else:

                    out["story_id"] = f"story_{idx + 1}"

                    resolved_via = "ordinal_fallback"

            else:

                # Last resort

                out["story_id"] = f"story_{idx + 1}"

                resolved_via = "ordinal_fallback"



        if resolved_via != "present":

            warnings.append(

                f"validator_schema_drift: story_scores[{idx}] missing story_id; "

                f"resolved via {resolved_via} → '{out['story_id']}'"

            )



    # ── invest ───────────────────────────────────────────────────────

    if "invest" not in out or not isinstance(out.get("invest"), dict):

        # Check for flat INVEST keys at item level

        invest_keys = {"independent", "negotiable", "valuable",

                       "estimable", "small", "testable"}

        found = invest_keys & set(out.keys())

        if found:

            inv = {}

            for k in invest_keys:

                inv[k] = float(out.pop(k, 0.0) or 0.0)

            inv["total_invest"] = sum(inv.values())

            out["invest"] = inv

        else:

            out["invest"] = _default_invest()

    else:

        inv = dict(out["invest"])

        inv.setdefault("total_invest", sum(

            float(inv.get(k, 0.0) or 0.0)

            for k in ("independent", "negotiable", "valuable",

                       "estimable", "small", "testable")

        ))

        out["invest"] = inv



    # ── iso ──────────────────────────────────────────────────────────

    if "iso" not in out or not isinstance(out.get("iso"), dict):

        iso_keys = {"necessary", "unambiguous", "verifiable",

                    "achievable", "traceable"}

        found = iso_keys & set(out.keys())

        if found:

            iso = {}

            for k in iso_keys:

                iso[k] = float(out.pop(k, 0.0) or 0.0)

            iso["total_iso"] = sum(iso.values())

            out["iso"] = iso

        else:

            out["iso"] = _default_iso()

    else:

        iso = dict(out["iso"])

        iso.setdefault("total_iso", sum(

            float(iso.get(k, 0.0) or 0.0)

            for k in ("necessary", "unambiguous", "verifiable",

                       "achievable", "traceable")

        ))

        out["iso"] = iso



    # ── invest zeros warning ─────────────────────────────────────────

    if out["invest"] == _default_invest():

        warnings.append(

            f"validator_schema_drift: story_scores[{idx}] '{out.get('story_id', '?')}' "

            f"had no INVEST scores; filled with zeros (status will be degraded)"

        )

    if out["iso"] == _default_iso():

        warnings.append(

            f"validator_schema_drift: story_scores[{idx}] '{out.get('story_id', '?')}' "

            f"had no ISO scores; filled with zeros (status will be degraded)"

        )



    # ── avg_score / status ───────────────────────────────────────────

    inv_total = float(out["invest"].get("total_invest", 0.0) or 0.0)

    iso_total = float(out["iso"].get("total_iso", 0.0) or 0.0)

    out.setdefault("avg_score", round((inv_total + iso_total) / 2.0, 3))

    out.setdefault("status", "warn")



    return out





def _coerce_quality_report(

    d: dict[str, Any],

    stories: list[dict[str, Any]] | None = None,

) -> tuple[dict[str, Any], list[str]]:

    """Normalise a quality_report dict that may use LLM-generated key aliases.



    The native validator produces:

      story_scores, global_summary, ambiguity_findings, recommendations



    The AF LLM may produce any of:

      story_results, story_quality, stories          → story_scores

      overall_summary, summary, quality_summary      → global_summary



    Additionally, individual story_scores entries may be raw story objects

    instead of proper StoryQuality records — we coerce each one.



    Returns:

        (coerced_dict, warnings)  — warnings is a list of strings to be

        appended to run_warnings for observability.

    """

    out = dict(d)

    coercion_warnings: list[str] = []



    # Build lookup maps from the known story set for traceability-safe ID resolution

    by_id: dict[str, str] = {}

    by_title: dict[str, str] = {}

    for s in (stories or []):

        if isinstance(s, dict):

            sid = str(s.get("story_id") or s.get("id") or "")

            if sid:

                by_id[sid] = sid

            raw_t = str(s.get("title") or "")

            if raw_t and sid:

                by_title[_canon_title(raw_t)] = sid



    # Normalise story_scores key

    if "story_scores" not in out:

        for alias in ("story_results", "story_quality", "stories",

                      "story_evaluations", "evaluations",

                      "story_qualities"):

            if alias in out:

                out["story_scores"] = out.pop(alias)

                coercion_warnings.append(

                    f"validator_schema_drift: story_scores key was '{alias}'; normalised"

                )

                break

    if "story_scores" not in out:

        out["story_scores"] = []



    # Coerce each story_scores entry into StoryQuality shape

    raw_scores = out.get("story_scores") or []

    if not isinstance(raw_scores, list):

        raw_scores = []

    coerced: list[dict[str, Any]] = []

    for i, item in enumerate(raw_scores):

        fixed = _coerce_story_score(item, i, by_id, by_title, coercion_warnings)

        if fixed is not None:

            coerced.append(fixed)

    out["story_scores"] = coerced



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



    # If any coercions fired, mark global_summary as degraded so dashboards notice

    if coercion_warnings:

        gs = dict(out["global_summary"])

        if gs.get("status") not in ("fail", "degraded"):

            gs["status"] = "degraded"

        out["global_summary"] = gs



    return out, coercion_warnings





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



    # Normalise individual gap items – AF LLMs may use "detail" instead of

    # "message" and omit "id".  Coerce to the canonical GapItem fields

    # (type, id, message, severity) so downstream GapReport(**…) doesn't crash.

    normalised_gaps: list[dict[str, Any]] = []

    for g in cov["gaps"]:

        if not isinstance(g, dict):

            continue

        ng = dict(g)

        # detail → message

        if "message" not in ng and "detail" in ng:

            ng["message"] = ng.pop("detail")

        ng.setdefault("message", "")

        # synthesise id when missing

        if "id" not in ng or not ng["id"]:

            ng["id"] = f"{ng.get('type', 'gap')}_{len(normalised_gaps) + 1}"

        ng.setdefault("type", "unknown")

        ng.setdefault("severity", "medium")

        normalised_gaps.append(ng)

    cov["gaps"] = normalised_gaps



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
    leaddev_story_snapshot = list(state.get("leaddev_story_snapshot") or [])
    derived_nfrs = list(state.get("derived_nfrs") or [])
    _clean_stories, _routed_nfrs, _routed_ids = quarantine_nfr_like_stories(stories)
    if _routed_nfrs:
        stories = _clean_stories
        derived_nfrs = merge_dedupe_derived_nfrs(derived_nfrs, _routed_nfrs)
        logger.warning(
            "[COMPOSER][NFR_QUARANTINE] routed=%s story_ids=%s",
            len(_routed_nfrs),
            _routed_ids,
        )

    quality_report_dict = state.get("quality_report") or {}

    gap_report_dict = state.get("gap_report") or {}

    uiux_pack = state.get("uiux_pack")

    dev_plan = state.get("dev_plan")

    agent_kit = state.get("agent_kit")

    rag_by_step = state.get("rag_by_step") or {}

    notes = list(state.get("notes") or [])



    rag_hits = state.get("rag_hits")

    if rag_hits is not None and not isinstance(rag_hits, RagHits):

        rag_hits = RagHits.model_validate(rag_hits)



    pins = state.get("pins") or {}



    _global_summary = ((state.get("quality_report") or {}).get("global_summary") or {})
    _official_quality_score = (
        _global_summary.get("official_quality_score")
        if isinstance(_global_summary, dict)
        else None
    )

    maf_meta = {

        "best_effort": bool(state.get("best_effort") or False),

        "iter_no": int(state.get("iter_no") or 0),

        "quality_score": (

            state.get("quality_score") if state.get("quality_score") is not None else None

        ),
        "coverage_adjusted_score": (
            state.get("coverage_adjusted_score")
            if state.get("coverage_adjusted_score") is not None
            else (state.get("quality_score") if state.get("quality_score") is not None else None)
        ),
        "official_quality_score": _official_quality_score,

        "quality_score_prev": (

            state.get("quality_score_prev") if state.get("quality_score_prev") is not None else None

        ),
        "score_semantics": (
            state.get("score_semantics")
            if isinstance(state.get("score_semantics"), dict)
            else {
                "official_quality_score": "base_deterministic_story_quality",
                "coverage_adjusted_score": "base_score_adjusted_by_gap/severity logic",
                "legacy_quality_score_alias": "coverage_adjusted_score",
            }
        ),
        "quality_score_legacy": True,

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



    _qr_coercion_warnings: list[str] = []

    if quality_report_dict:

        _qr_dict, _qr_coercion_warnings = _coerce_quality_report(

            dict(quality_report_dict), stories=stories

        )

    else:

        _qr_dict = {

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



    # Inject coercion warnings into run_warnings for observability

    if _qr_coercion_warnings:

        maf_meta["run_warnings"] = list(maf_meta.get("run_warnings") or []) + _qr_coercion_warnings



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



    # Agent kit (DDA agent definitions — roles, IDs, goals)

    if agent_kit:

        artifacts_bytes["agent_kit.json"] = (

            "agent_kit_json",

            "application/json",

            _canonical_json_bytes(agent_kit),

        )



    # Per-step RAG hits (audit trail: what context each agent received)

    if rag_by_step:

        _rbs_serialisable: dict[str, Any] = {}

        for step_key, step_hits in rag_by_step.items():

            _rbs_serialisable[step_key] = (

                step_hits.model_dump() if hasattr(step_hits, "model_dump")

                else (step_hits.dict() if hasattr(step_hits, "dict") else step_hits)

            )

        artifacts_bytes["rag_by_step.json"] = (

            "rag_by_step_json",

            "application/json",

            _canonical_json_bytes(_rbs_serialisable),

        )



    # Stories + docs via existing composer tools

    stories_json = export_stories_json(story_set)

    stories_md = export_stories_md(story_set, derived_nfrs=derived_nfrs)

    srs_md = compose_srs(

        context_pack=ctx, story_set=story_set, quality_report=quality,

        uiux_pack=uiux_pack, dev_plan=dev_plan,

        brief=brief, gap_report=gap_report_dict, notes=notes,

    )

    # Normalise uiux_pack and dev_plan to dicts for the enriched traceability CSV

    _uiux_dict_for_trace = uiux_pack if isinstance(uiux_pack, dict) else (

        uiux_pack.model_dump() if hasattr(uiux_pack, "model_dump") else None

    )

    _devplan_dict_for_trace = dev_plan if isinstance(dev_plan, dict) else (

        dev_plan.model_dump() if hasattr(dev_plan, "model_dump") else None

    )

    trace_csv = export_traceability_csv(story_set, uiux_pack=_uiux_dict_for_trace, dev_plan=_devplan_dict_for_trace)

    api_spec_md = compose_api_spec(story_set, dev_plan=dev_plan)



    artifacts_bytes["stories.json"] = ("stories_json", "application/json", stories_json)

    artifacts_bytes["stories.md"] = ("stories_md", "text/markdown; charset=utf-8", stories_md)

    artifacts_bytes["srs.md"] = ("srs_md", "text/markdown; charset=utf-8", srs_md)
    _add_document_variants(
        artifacts_bytes,
        base_name="stories",
        markdown_bytes=stories_md,
        title="User Stories",
        include_markdown=False,
    )
    _add_document_variants(
        artifacts_bytes,
        base_name="srs",
        markdown_bytes=srs_md,
        title="Software Requirements Specification",
        include_markdown=False,
    )

    artifacts_bytes["traceability.csv"] = (

        "traceability_csv",

        "text/csv; charset=utf-8",

        trace_csv,

    )

    # Phase 5: traceability summary JSON artifact

    _trace_summary = build_traceability_summary(story_set, uiux_pack=_uiux_dict_for_trace, dev_plan=_devplan_dict_for_trace)

    artifacts_bytes["traceability_summary.json"] = (

        "traceability_summary_json",

        "application/json",

        _canonical_json_bytes(_trace_summary),

    )

    _evidence_map = _build_evidence_map(
        stories=stories,
        uiux_pack=_uiux_dict_for_trace,
        dev_plan=_devplan_dict_for_trace,
    )
    artifacts_bytes["evidence_map.json"] = (
        "evidence_map_json",
        "application/json",
        _canonical_json_bytes(_evidence_map),
    )

    artifacts_bytes["api_spec.md"] = (

        "api_spec_md",

        "text/markdown; charset=utf-8",

        api_spec_md,

    )
    _add_document_variants(
        artifacts_bytes,
        base_name="api_spec",
        markdown_bytes=api_spec_md,
        title="API Specification",
        include_markdown=False,
    )



    # UIUX Spec (Phase 6)

    uiux_spec_md = compose_uiux_spec(uiux_pack)

    artifacts_bytes["uiux_spec.md"] = (

        "uiux_spec_md",

        "text/markdown; charset=utf-8",

        uiux_spec_md,

    )
    _add_document_variants(
        artifacts_bytes,
        base_name="uiux_spec",
        markdown_bytes=uiux_spec_md,
        title="UI/UX Specification",
        include_markdown=False,
    )



    # DevPlan Spec (Phase 6)

    devplan_spec_md = compose_devplan_spec(dev_plan)

    artifacts_bytes["devplan_spec.md"] = (

        "devplan_spec_md",

        "text/markdown; charset=utf-8",

        devplan_spec_md,

    )
    _add_document_variants(
        artifacts_bytes,
        base_name="devplan_spec",
        markdown_bytes=devplan_spec_md,
        title="Development Plan Specification",
        include_markdown=False,
    )

    # Combined LeadDev engineering spec (Sprint 7)
    _leaddev_stories_for_spec = leaddev_story_snapshot if leaddev_story_snapshot else stories
    leaddev_engineering_spec_md = compose_leaddev_engineering_spec(
        dev_plan=dev_plan,
        stories=_leaddev_stories_for_spec,
        uiux_pack=uiux_pack,
    )
    artifacts_bytes["leaddev_engineering_spec.md"] = (
        "leaddev_engineering_spec",
        "text/markdown; charset=utf-8",
        leaddev_engineering_spec_md,
    )
    _add_document_variants(
        artifacts_bytes,
        base_name="leaddev_engineering_spec",
        markdown_bytes=leaddev_engineering_spec_md,
        title="Lead Developer Engineering Specification",
        include_markdown=False,
    )



    # Gap Report Markdown (Phase 6)

    gap_report_md = compose_gap_report(gap_report_dict)

    artifacts_bytes["gap_report.md"] = (

        "gap_report_md",

        "text/markdown; charset=utf-8",

        gap_report_md,

    )



    # UIUX + DevPlan as canonical JSON for programmatic consumption

    if uiux_pack:

        uiux_dict = uiux_pack.model_dump() if hasattr(uiux_pack, "model_dump") else (

            uiux_pack.dict() if hasattr(uiux_pack, "dict") else uiux_pack

        )

        artifacts_bytes["uiux_pack.json"] = (

            "uiux_pack_json",

            "application/json",

            _canonical_json_bytes(uiux_dict),

        )

    if dev_plan:

        devplan_dict = dev_plan.model_dump() if hasattr(dev_plan, "model_dump") else (

            dev_plan.dict() if hasattr(dev_plan, "dict") else dev_plan

        )

        artifacts_bytes["dev_plan.json"] = (

            "dev_plan_json",

            "application/json",

            _canonical_json_bytes(devplan_dict),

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

    strict_artifact_format_audit = _is_strict_artifact_format_audit_enabled()
    artifact_format_audit = audit_required_artifact_formats(composer_artifacts)
    maf_meta["artifact_format_audit"] = {
        **artifact_format_audit,
        "strict_mode": strict_artifact_format_audit,
    }
    _enforce_artifact_format_audit(
        audit_result=artifact_format_audit,
        strict_enabled=strict_artifact_format_audit,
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

        "artifact_format_audit": maf_meta.get("artifact_format_audit"),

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

