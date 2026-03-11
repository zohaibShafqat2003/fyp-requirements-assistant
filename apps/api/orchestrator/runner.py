# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import asyncio
import logging
import time

from pydantic import ValidationError

# L1 imports
from dda.models import BriefInput, DomainPack, AgentKit
from dda.factory import prepare_agentkit

# L2 imports
from rag.index import search as rag_search, get_manifest_hash as rag_get_manifest_hash
from rag.models import RagSearchFilters

# L3 orchestrator components
from orchestrator.client import ModelClient, ModelConfig
from orchestrator.state import ContextPack, StorySet, SrsBundleLite
from orchestrator.agents import SystemAnalystAgent, BusinessAnalystAgent
from orchestrator.store import store_artifacts
from orchestrator.trace import emit_trace  # Phase 3: persistent trace

# L4 validation components (Phase 4)
from validate.models import (
    StoryForValidation,
    QualityReport,
    GapReport,
    StoryQuality,
    GlobalQualitySummary,
)
from validate.rules import score_invest, score_iso, aggregate_scores
from validate.ambiguity import detect_ambiguities
from validate.dedupe import dedupe_stories
from validate.coverage import compute_coverage

# L5 composer components (Phase 1/2)
from composer import compose_all

# L6 Step 6: Observability
from observability.metrics import metrics, MetricNames
from observability.run_stats import RunStats, create_run_stats, finalize_run_stats, get_current_run_stats
from observability.correlation import (
    CorrelationContext,
    create_context,
    set_current_context,
    clear_current_context,
    correlation_scope,
)

logger = logging.getLogger(__name__)


def _to_story_for_validation(story) -> StoryForValidation:
    """
    Convert Story schema to StoryForValidation.
    Uses defensive getattr to handle potential field variations.
    """
    # Defensive: handle 'story', 'text', or 'body' field names
    story_text = (
        getattr(story, "story", None)
        or getattr(story, "text", None)
        or getattr(story, "body", None)
        or ""
    )
    
    return StoryForValidation(
        id=story.id,
        title=story_text,
        story=story_text,
        persona=getattr(story, "persona", None),
        journey=getattr(story, "journey", None),
        objective=getattr(story, "objective", None),
        ac=getattr(story, "ac", []) or [],
        tags=getattr(story, "tags", []) or [],
    )


def _run_quality_and_gaps(
    stories: list,
    domain: str,
    ontology_ref: str,
    session_id: str,
) -> tuple[QualityReport, GapReport]:
    """
    Execute L4 validation: quality scoring, dedupe, and coverage auditing.
    Returns (QualityReport, GapReport) tuple for inclusion in SrsBundleLite.
    """
    # Convert to validation format
    validation_stories = [_to_story_for_validation(s) for s in stories]
    
    # Phase 1: Quality scoring (INVEST + ISO + ambiguity)
    story_scores: list[StoryQuality] = []
    for vs in validation_stories:
        invest = score_invest(vs)
        iso = score_iso(vs)
        avg_invest, avg_iso, status, thresholds_met = aggregate_scores(invest, iso)
        story_scores.append(
            StoryQuality(
                story_id=vs.id,
                invest=invest,
                iso=iso,
                avg_score=round(avg_invest + avg_iso, 2),
                status=status,
                thresholds_met=thresholds_met,
            )
        )
    
    # Global summary
    total_stories = len(story_scores)
    passed = sum(1 for sq in story_scores if sq.status == "pass")
    warned = sum(1 for sq in story_scores if sq.status == "warn")
    failed = sum(1 for sq in story_scores if sq.status == "fail")

    avg_invest, avg_iso, status, thresholds_met = aggregate_scores(
        [sq.invest for sq in story_scores],
        [sq.iso for sq in story_scores],
    )

    global_summary = GlobalQualitySummary(
        avg_invest=avg_invest,
        avg_iso=avg_iso,
        status=status,
        thresholds_met=thresholds_met,
        total_stories=total_stories,
        passed=passed,
        warned=warned,
        failed=failed,
    )
    
    # Detect ambiguities
    ambiguity_findings = detect_ambiguities(validation_stories)

    quality_report = QualityReport(
        story_scores=story_scores,
        global_summary=global_summary,
        ambiguity_findings=ambiguity_findings,
        recommendations=[],
    )
    
    # Phase 2: Dedupe
    dedupe_result = dedupe_stories(validation_stories)
    
    # Phase 3: Coverage
    coverage_result = compute_coverage(validation_stories, domain, ontology_ref)
    
    # Combine into GapReport
    gap_report = GapReport(
        dedupe=dedupe_result,
        coverage=coverage_result,
    )
    
    return quality_report, gap_report


class OrchestratorError(Exception):
    """Raised when the L3 pipeline fails at any step."""


def _normalize_domain_for_rag(domain: str) -> str:
    """
    Map human-readable domain names to RAG domain slugs.

    L1 might return things like:
      - "Hospital Management"
      - "School Management"
      - "E-commerce Platform"

    RAG expects folder/domain keys like:
      - "hospital"
      - "school"
      - "ecommerce"
    """
    s = domain.strip().lower()

    if "hospital" in s:
        return "hospital"
    if "school" in s or "campus" in s:
        return "school"
    if "e-commerce" in s or "ecommerce" in s or "e-comm" in s or "store" in s or "shop" in s:
        return "ecommerce"

    # Fallback: just return lowercased string (may still fail, but logged)
    return s


def _get_rag_hits(
    *,
    domain_pack: DomainPack,
    brief: BriefInput,
    k: int = 8,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """
    Wrapper around L2 RAG search.

    Uses the brief scope as query text and filters by the detected domain.
    
    Returns:
        (normalized_hits, rag_manifest_hash) - manifest_hash for run pinning
    """
    query = brief.scope or brief.title or ""
    rag_domain = _normalize_domain_for_rag(domain_pack.domain)
    rag_manifest_hash = None
    
    # Track RAG search timing
    start_time = time.perf_counter()

    # Expecting rag_search(query: str, filters: RagSearchFilters, k: int) -> (List[RagHit], manifest)
    try:
        filters = RagSearchFilters(domain=rag_domain)
        hits, _manifest = rag_search(
            query=query,
            filters=filters,
            k=k,
        )
        # Get the manifest hash for run pinning
        rag_manifest_hash = rag_get_manifest_hash()
    except Exception as e:  # noqa: BLE001
        logger.error("RAG search failed", exc_info=e)
        # For MVP, we treat empty hits as allowed but log a warning
        hits = []
    
    # Record RAG search metrics
    duration_ms = (time.perf_counter() - start_time) * 1000
    metrics.counter_inc(MetricNames.RAG_SEARCH_TOTAL)
    metrics.histogram_observe(MetricNames.RAG_SEARCH_DURATION_MS, duration_ms)
    
    # Record to run stats if tracking
    run_stats = get_current_run_stats()
    if run_stats:
        run_stats.record_rag_search(duration_ms, len(hits), rag_manifest_hash)

    # Normalize each hit to at least contain a `text` field
    normalized: List[Dict[str, Any]] = []
    for hit in hits:
        # hit is RagHit model; use snippet as text
        text = getattr(hit, "snippet", "")
        normalized.append(
            {
                "id": getattr(hit, "id", None),
                "score": getattr(hit, "score", None),
                "source": getattr(hit, "source", None),
                "text": text,
                "title": getattr(hit, "title", None),
                "journey": getattr(hit, "journey", None),
                "persona": getattr(hit, "persona", None),
                "tags": getattr(hit, "tags", None),
            }
        )
    return normalized, rag_manifest_hash


def _build_summary(domain_pack: DomainPack, story_set: StorySet) -> str:
    """
    Simple human-readable summary for SrsBundleLite.
    """
    n = len(story_set.stories)
    domain = domain_pack.domain
    journey = getattr(domain_pack, "journey", None) or "n/a"
    return f"{n} stories generated for domain '{domain}' (journey: {journey})."


def _build_stats(domain_pack: DomainPack, story_set: StorySet) -> Dict[str, Any]:
    """
    Stats object for SrsBundleLite.stats.
    """
    story_count = len(story_set.stories)
    personas = sorted({getattr(s, "persona", None) for s in story_set.stories if getattr(s, "persona", None)})
    journeys = sorted({getattr(s, "journey", None) for s in story_set.stories if getattr(s, "journey", None)})

    return {
        "story_count": story_count,
        "persona_count": len(personas),
        "journey_count": len(journeys),
        "personas": personas,
        "journeys": journeys,
        "domain": domain_pack.domain,
        "journey": getattr(domain_pack, "journey", None),
        "ontology_ref": getattr(domain_pack, "ontology_ref", None),
    }


async def run_brief_pipeline(
    *,
    session_id: str,
    run_id: str,
    brief: BriefInput,
    db,
    model_config: Optional[ModelConfig] = None,
) -> SrsBundleLite:
    """
    Minimal L3 pipeline for a single brief.

    Sequence:
    1) L1: Domain detection + AgentKit construction
    2) L2: RAG search for contextual examples
    3) L3: SystemAnalystAgent → ContextPack
    4) L3: BusinessAnalystAgent → StorySet
    5) Compose SrsBundleLite

    Args:
        session_id: Session identifier (for in-memory state/SSE)
        run_id: Persistent run identifier (for database persistence)
        brief: Input brief
        db: Database session (for trace persistence)
        model_config: Optional model configuration

    Raises OrchestratorError on any failure.
    """

    logger.info("L3 run started", extra={"session_id": session_id, "run_id": run_id})
    
    # L6 Step 6: Initialize run stats tracking
    run_stats = create_run_stats(run_id=run_id, session_id=session_id)
    metrics.counter_inc(MetricNames.RUNS_STARTED_TOTAL)
    metrics.gauge_inc(MetricNames.RUNS_IN_PROGRESS)
    
    # L6 Step 6: Set up correlation context for this run
    correlation_ctx = create_context(
        session_id=session_id,
        run_id=run_id,
        agent="orchestrator",
    )
    set_current_context(correlation_ctx)

    # 1) Model client (deterministic config)
    cfg = model_config or ModelConfig.from_env()
    model_client = ModelClient(config=cfg)

    # 2) L1: AgentKit (full pipeline: detect domain + build agents)
    run_stats.start_stage("L1_DDA")
    try:
        agent_kit: AgentKit = prepare_agentkit(brief)
        domain_pack = agent_kit.domain_pack
        run_stats.end_stage("L1_DDA")
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="Orchestrator",
            type="domain_detected",
            data={
                "message": f"Detected domain '{domain_pack.domain}' (journey: {domain_pack.journey or 'N/A'})",
                "domain": domain_pack.domain,
                "journey": getattr(domain_pack, "journey", None),
                "ontology_ref": getattr(domain_pack, "ontology_ref", None),
                "confidence": getattr(domain_pack, "confidence", None),
            },
        )
        dda_preview = []
        for a in agent_kit.agents[:5]:
            dda_preview.append(
                {
                    "id": a.id,
                    "role": a.role,
                    "goals": getattr(a, "goals", [])[:3],
                    "journey": getattr(a, "journey", None),
                }
            )

        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="Orchestrator",
            type="agent_kit_built",
            data={
                "message": f"Built AgentKit with {len(agent_kit.agents)} agents",
                "domain": domain_pack.domain,
                "agent_count": len(agent_kit.agents),
                "roles": [a.role for a in agent_kit.agents],
                "preview": dda_preview,
            },
        )
        await asyncio.sleep(0.2)
    except Exception as e:  # noqa: BLE001
        logger.error("AgentKit preparation failed", exc_info=e)
        raise OrchestratorError(f"AgentKit preparation failed: {e}") from e

    # 3) L2: RAG search (contextual examples)
    run_stats.start_stage("L2_RAG")
    rag_hits, rag_manifest_hash = _get_rag_hits(domain_pack=domain_pack, brief=brief, k=8)
    run_stats.end_stage("L2_RAG")
    
    # Pin the RAG manifest hash to the run for exact replay
    if rag_manifest_hash and db:
        from db import repo
        repo.update_run_rag_manifest(db, run_id=run_id, rag_manifest_hash=rag_manifest_hash)
        logger.info(f"Pinned RAG manifest hash: {rag_manifest_hash[:12]}...")

    sample_hits = []
    for h in rag_hits[:3]:
        text = h.get("text", "") or ""
        if len(text) > 200:
            text = text[:200] + "..."
        sample_hits.append(
            {
                "source": h.get("source"),
                "score": h.get("score"),
                "snippet": text,
            }
        )

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="Orchestrator",
        type="rag_hits_retrieved",
        data={
            "message": f"RAG retrieved {len(rag_hits)} hits for domain context",
            "hit_count": len(rag_hits),
            "rag_manifest_hash": rag_manifest_hash,
            "preview": sample_hits,
        },
    )
    await asyncio.sleep(0.2)

    # 3b) SystemAgent: show what context will be sent into SystemAnalyst
    scope_excerpt = (
        (brief.scope[:240] + "...")
        if brief.scope and len(brief.scope) > 240
        else (brief.scope or "")
    )

    sa_rag_snippets = []
    for idx, hit in enumerate(rag_hits[:3]):
        text = hit.get("text") or ""
        if len(text) > 220:
            text = text[:220] + "..."
        sa_rag_snippets.append(
            {
                "idx": idx,
                "source": hit.get("source"),
                "score": hit.get("score"),
                "snippet": text,
            }
        )

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="SystemAgent",
        type="context_assembled",
        data={
            "message": "Assembled context from user brief + DDA + RAG hits for SystemAnalyst",
            "brief_title": brief.title,
            "brief_scope_excerpt": scope_excerpt,
            "domain": domain_pack.domain,
            "journey": domain_pack.journey,
            "rag_snippets": sa_rag_snippets,
        },
    )
    await asyncio.sleep(0.2)

    # 4) L3: SystemAnalystAgent → ContextPack
    run_stats.start_stage("L3_SystemAnalyst")
    sa_agent = SystemAnalystAgent(model_client=model_client)
    try:
        context_pack: ContextPack = sa_agent.run(
            brief=brief,
            domain_pack=domain_pack,
            agent_kit=agent_kit,
            rag_hits=rag_hits,
        )
        run_stats.record_agent_call(tokens_in=500, tokens_out=800)  # Estimate
        run_stats.end_stage("L3_SystemAnalyst")
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="SystemAnalyst",
            type="context_pack_generated",
            data={
                "message": "Built ContextPack from brief + DDA + RAG",
                "main_goals": context_pack.main_goals,
                "key_personas": context_pack.key_personas,
                "core_journeys": context_pack.core_journeys,
            },
        )
        await asyncio.sleep(0.2)
    except Exception as e:  # noqa: BLE001
        logger.error("SystemAnalystAgent failed", exc_info=e)
        raise OrchestratorError(f"SystemAnalystAgent failed: {e}") from e

    # 5) L3: BusinessAnalystAgent → StorySet
    run_stats.start_stage("L3_BusinessAnalyst")
    ba_agent = BusinessAnalystAgent(model_client=model_client)
    try:
        story_set: StorySet = ba_agent.run(
            context_pack=context_pack,
            agent_kit=agent_kit,
            rag_hits=rag_hits,
        )
        run_stats.record_agent_call(tokens_in=1000, tokens_out=2000)  # Estimate
        run_stats.end_stage("L3_BusinessAnalyst")

        sample_stories = []
        for s in story_set.stories[:3]:
            sample_stories.append(
                {
                    "id": s.id,
                    "persona": s.persona,
                    "journey": s.journey,
                    "title": s.title,
                    "story": s.story,
                    "ac": list(s.ac[:3]),
                }
            )

        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="BusinessAnalyst",
            type="stories_generated",
            data={
                "message": f"Generated {len(story_set.stories)} stories",
                "story_count": len(story_set.stories),
                "personas": sorted({s.persona for s in story_set.stories if getattr(s, 'persona', None)}),
                "journeys": sorted({s.journey for s in story_set.stories if getattr(s, 'journey', None)}),
                "sample_stories": sample_stories,
            },
        )
        await asyncio.sleep(0.2)
    except Exception as e:  # noqa: BLE001
        logger.error("BusinessAnalystAgent failed", exc_info=e)
        raise OrchestratorError(f"BusinessAnalystAgent failed: {e}") from e

    # 5b) L4: Quality & Governance validation (Phase 4)
    run_stats.start_stage("L4_Quality")
    try:
        quality_report, gap_report = _run_quality_and_gaps(
            stories=story_set.stories,
            domain=domain_pack.domain,
            ontology_ref=f"{domain_pack.domain}-v1",
            session_id=session_id,
        )
        run_stats.end_stage("L4_Quality")
        
        # Record quality metrics for observability
        if quality_report and quality_report.global_summary:
            avg_invest = sum(sq.invest.total_invest for sq in quality_report.story_qualities) / len(quality_report.story_qualities) if quality_report.story_qualities else 0
            avg_iso = sum(sq.iso.total_iso for sq in quality_report.story_qualities) / len(quality_report.story_qualities) if quality_report.story_qualities else 0
            
            # Calculate coverage score from summary (covered items / total items)
            coverage_score = None
            if gap_report and gap_report.coverage:
                summary = gap_report.coverage.summary
                total_journeys = len(summary.journeys_covered) + len(summary.journeys_missing)
                covered_journeys = len(summary.journeys_covered)
                coverage_score = (covered_journeys / total_journeys * 100) if total_journeys > 0 else None
            
            run_stats.record_quality(
                avg_invest=avg_invest,
                avg_iso=avg_iso,
                story_count=len(story_set.stories),
                coverage_score=coverage_score,
            )
            # Update global gauges
            metrics.gauge_set(MetricNames.QUALITY_AVG_INVEST, avg_invest)
            metrics.gauge_set(MetricNames.QUALITY_AVG_ISO, avg_iso)
        
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="QualityValidator",
            type="validation_completed",
            data={
                "message": "L4 quality scoring, dedupe, and coverage auditing complete",
                "passed": quality_report.global_summary.passed,
                "warned": quality_report.global_summary.warned,
                "failed": quality_report.global_summary.failed,
                "avg_score_global": quality_report.global_summary.avg_score_global,
                "ambiguities_found": len(quality_report.ambiguities),
                "merges": len(gap_report.dedupe.merges),
                "clusters": len(gap_report.dedupe.clusters),
                "total_gaps": len(gap_report.coverage.gaps),
            },
        )
        await asyncio.sleep(0.2)
    except Exception as e:  # noqa: BLE001
        logger.error("L4 validation failed", exc_info=e)
        # Non-fatal: log but continue with None reports
        quality_report = None
        gap_report = None

    # 5c) L5: Composer - Generate downloadable artifacts (Phase 1/2)
    run_stats.start_stage("L5_Composer")
    try:
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="Composer",
            type="composer_started",
            data={
                "message": "L5 Composer started - generating artifacts",
            },
        )
        
        artifacts = compose_all(
            run_id=session_id,
            context_pack=context_pack,
            story_set=story_set,
            quality_report=quality_report,
            gap_report=gap_report,
            domain_pack=domain_pack,
        )
        
        store_artifacts(session_id, artifacts)
        run_stats.artifact_count = len(artifacts.artifacts)
        run_stats.end_stage("L5_Composer")
        
        await emit_trace(
            db=db,
            session_id=session_id,
            run_id=run_id,
            agent="Composer",
            type="composer_done",
            data={
                "message": "L5 Composer completed",
                "artifact_count": len(artifacts.artifacts),
            },
        )
        await asyncio.sleep(0.2)
    except Exception as e:  # noqa: BLE001
        logger.error("L5 Composer failed", exc_info=e)
        run_stats.end_stage("L5_Composer")
        # Non-fatal: log but continue without artifacts

    # 6) Compose SrsBundleLite (minimal bundle for MVP)
    try:
        summary = _build_summary(domain_pack, story_set)
        stats = _build_stats(domain_pack, story_set)

        bundle = SrsBundleLite(
            domain=domain_pack.domain,
            summary=summary,
            stats=stats,
            stories=story_set.stories,
            version=1,
            quality_report=quality_report,
            gap_report=gap_report,
        )
    except ValidationError as e:
        logger.error("Failed to build SrsBundleLite", exc_info=e)
        raise OrchestratorError(f"Failed to build SrsBundleLite: {e}") from e

    # L6 Step 6: Finalize run stats and persist
    stats_json = finalize_run_stats(status="completed")
    metrics.counter_inc(MetricNames.RUNS_COMPLETED_TOTAL)
    metrics.gauge_dec(MetricNames.RUNS_IN_PROGRESS)
    
    # Update token counters
    if stats_json:
        metrics.counter_inc(MetricNames.TOKENS_IN_TOTAL, stats_json.get("tokens_in_est_total", 0))
        metrics.counter_inc(MetricNames.TOKENS_OUT_TOTAL, stats_json.get("tokens_out_est_total", 0))
        
        # Persist stats to runs.stats_json if db available
        if db:
            try:
                from db import repo
                repo.update_run_status(
                    db,
                    run_id=run_id,
                    status="completed",
                    stats_json=stats_json,
                )
            except Exception as e:
                logger.warning(f"Failed to persist run stats: {e}")

    # L6 Step 6: Clear correlation context
    clear_current_context()

    logger.info(
        "L3 run completed",
        extra={
            "session_id": session_id,
            "domain": domain_pack.domain,
            "story_count": len(story_set.stories),
            "duration_ms": stats_json.get("duration_ms_total") if stats_json else None,
        },
    )

    return bundle
