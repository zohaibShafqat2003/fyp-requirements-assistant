from typing import Any
import json

from .models import Artifact, BundleArtifacts
from .stories import export_stories_json, export_stories_md
from .srs import compose_srs
from .traceability import export_traceability_csv
from .api_spec import compose_api_spec
from .uiux_spec import compose_uiux_spec
from .devplan_spec import compose_devplan_spec
from .gap_report import compose_gap_report
from .bundle import build_manifest, build_zip_bundle
from .trace_log import build_trace_jsonl

from orchestrator.state import StorySet, ContextPack
from validate.models import QualityReport, GapReport
from dda.models import DomainPack


def compose_all(
    *,
    run_id: str,
    context_pack: ContextPack,
    story_set: StorySet,
    quality_report: QualityReport,
    gap_report: GapReport,
    domain_pack: DomainPack,
    uiux_pack: Any = None,
    dev_plan: Any = None,
    derived_nfrs: Any = None,
    brief: Any = None,
    notes: Any = None,
) -> BundleArtifacts:
    """
    L5 entry point: compose all artifacts from pipeline outputs.
    
    Phase 3: Generate story exports (stories.json, stories.md).
    Phase 4: Generate SRS document (srs.md).
    Phase 5: Generate traceability matrix (traceability.csv), API spec (api_spec.md), quality report (quality.json), and trace log (trace.jsonl).
    Phase 6: Generate UIUX spec (uiux_spec.md), DevPlan spec (devplan_spec.md), bundle manifest (manifest.json) and ZIP packaging (bundle.zip).
    
    Returns BundleArtifacts with up to 13 artifacts total (trace.jsonl is optional if no trace events).
    """
    artifacts: dict[str, Artifact] = {}

    # 1) Stories JSON
    stories_json_bytes = export_stories_json(story_set)
    artifacts["stories.json"] = Artifact(
        name="stories.json",
        content_type="application/json",
        data=stories_json_bytes,
    )

    # 2) Stories Markdown
    stories_md_bytes = export_stories_md(story_set, derived_nfrs=list(derived_nfrs or []))
    artifacts["stories.md"] = Artifact(
        name="stories.md",
        content_type="text/markdown; charset=utf-8",
        data=stories_md_bytes,
    )

    # 3) SRS Document (Phase 4)
    srs_bytes = compose_srs(
        context_pack=context_pack,
        story_set=story_set,
        quality_report=quality_report,
        uiux_pack=uiux_pack,
        dev_plan=dev_plan,
        brief=brief,
        gap_report=gap_report,
        notes=notes,
    )
    artifacts["srs.md"] = Artifact(
        name="srs.md",
        content_type="text/markdown; charset=utf-8",
        data=srs_bytes,
    )

    # 4) Traceability Matrix (Phase 5)
    trace_csv_bytes = export_traceability_csv(story_set)
    artifacts["traceability.csv"] = Artifact(
        name="traceability.csv",
        content_type="text/csv; charset=utf-8",
        data=trace_csv_bytes,
    )

    # 5) API Spec (Phase 5)
    api_spec_bytes = compose_api_spec(story_set, dev_plan=dev_plan)
    artifacts["api_spec.md"] = Artifact(
        name="api_spec.md",
        content_type="text/markdown; charset=utf-8",
        data=api_spec_bytes,
    )

    # 5b) UIUX Spec (Phase 6)
    uiux_spec_bytes = compose_uiux_spec(uiux_pack)
    artifacts["uiux_spec.md"] = Artifact(
        name="uiux_spec.md",
        content_type="text/markdown; charset=utf-8",
        data=uiux_spec_bytes,
    )

    # 5c) DevPlan Spec (Phase 6)
    devplan_spec_bytes = compose_devplan_spec(dev_plan)
    artifacts["devplan_spec.md"] = Artifact(
        name="devplan_spec.md",
        content_type="text/markdown; charset=utf-8",
        data=devplan_spec_bytes,
    )

    # 5d) Gap Report Markdown (Phase 6)
    gap_report_md_bytes = compose_gap_report(gap_report)
    artifacts["gap_report.md"] = Artifact(
        name="gap_report.md",
        content_type="text/markdown; charset=utf-8",
        data=gap_report_md_bytes,
    )

    # 6) Quality Report JSON
    quality_json_bytes = json.dumps(
        quality_report.model_dump(), indent=2, ensure_ascii=False
    ).encode("utf-8")
    artifacts["quality.json"] = Artifact(
        name="quality.json",
        content_type="application/json",
        data=quality_json_bytes,
    )

    # 7) Trace Log JSONL (NEW)
    # Use lazy import to avoid circular dependency
    from orchestrator.store import get_trace_records
    trace_records = get_trace_records(run_id) or []
    if trace_records:
        trace_jsonl_bytes = build_trace_jsonl(trace_records)
        artifacts["trace.jsonl"] = Artifact(
            name="trace.jsonl",
            content_type="application/x-ndjson",  # JSON Lines MIME type
            data=trace_jsonl_bytes,
        )

    # -------------------------------
    # 8) Manifest (Phase 6)
    # -------------------------------
    domain_id = getattr(domain_pack, "domain", None) or getattr(
        domain_pack, "domain_id", None
    )

    manifest_bytes = build_manifest(
        run_id=run_id,
        domain_id=domain_id,
        artifacts=artifacts,
        extra={
            "story_count": len(getattr(story_set, "stories", [])),
        },
    )

    artifacts["manifest.json"] = Artifact(
        name="manifest.json",
        content_type="application/json",
        data=manifest_bytes,
    )

    # -------------------------------
    # 9) ZIP Bundle (Phase 6)
    # -------------------------------
    zip_bytes = build_zip_bundle(artifacts=artifacts, manifest_bytes=manifest_bytes)
    artifacts["bundle.zip"] = Artifact(
        name="bundle.zip",
        content_type="application/zip",
        data=zip_bytes,
    )

    return BundleArtifacts(artifacts=artifacts)


__all__ = [
    "Artifact",
    "BundleArtifacts",
    "compose_all",
    "compose_uiux_spec",
    "compose_devplan_spec",
    "compose_gap_report",
]
