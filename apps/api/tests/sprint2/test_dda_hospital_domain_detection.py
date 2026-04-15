from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dda.detector import detect_domain
from dda.models import BriefInput


BRIEFS_DIR = Path(__file__).resolve().parents[1] / "sprint2" / "hospital_briefs"


def _load_brief(path: Path) -> BriefInput:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return BriefInput(**payload["brief"])


def test_all_hospital_stress_briefs_detect_hospital():
    files = sorted(BRIEFS_DIR.glob("*.json"))
    assert len(files) == 10

    for brief_file in files:
        dp = detect_domain(_load_brief(brief_file))
        assert dp.domain_id == "hospital", f"{brief_file.name} -> {dp.domain_id}"
        assert dp.ontology_ref == "hospital-v1"
        assert dp.confidence >= 0.5
