from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "tests" / "benchmarks" / "hospital_management_benchmark_edition.json"
HOSPITAL = ROOT / "tests" / "sprint2" / "hospital_briefs"
CROSS = ROOT / "tests" / "sprint2" / "cross_domain_briefs"


def test_benchmark_has_rich_brief_v2():
    payload = json.loads(BENCH.read_text(encoding="utf-8"))
    rb = payload.get("rich_brief")
    assert isinstance(rb, dict)
    assert rb.get("schema_version") == "v2"


def test_sprint2_brief_counts():
    assert len(list(HOSPITAL.glob("*.json"))) == 10
    assert len(list(CROSS.glob("*.json"))) >= 2
