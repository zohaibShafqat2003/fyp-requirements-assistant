from __future__ import annotations

from typing import Any

from composer.models import Artifact

REQUIRED_SPRINT10_ARTIFACTS = [
    "srs.md",
    "srs.docx",
    "srs.pdf",
    "stories.json",
    "stories.md",
    "stories.docx",
    "stories.pdf",
    "uiux_spec.md",
    "uiux_spec.docx",
    "uiux_spec.pdf",
    "api_spec.md",
    "api_spec.docx",
    "api_spec.pdf",
    "devplan_spec.md",
    "devplan_spec.docx",
    "devplan_spec.pdf",
    "leaddev_engineering_spec.md",
    "leaddev_engineering_spec.docx",
    "leaddev_engineering_spec.pdf",
    "quality_report.json",
    "gap_report.json",
    "traceability.csv",
    "trace.jsonl",
]


def audit_required_artifact_formats(
    artifacts: dict[str, Artifact],
) -> dict[str, Any]:
    names = set(artifacts.keys())
    missing = sorted(
        name for name in REQUIRED_SPRINT10_ARTIFACTS if name not in names
    )
    empty = sorted(
        name
        for name, artifact in artifacts.items()
        if name in REQUIRED_SPRINT10_ARTIFACTS and not artifact.data
    )
    return {
        "status": "pass" if not missing and not empty else "fail",
        "required_count": len(REQUIRED_SPRINT10_ARTIFACTS),
        "actual_required_present": len(REQUIRED_SPRINT10_ARTIFACTS) - len(missing),
        "missing": missing,
        "empty": empty,
    }
