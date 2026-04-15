from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dda.detector import detect_domain
from dda.models import BriefInput


BRIEF_FILE = Path(__file__).resolve().parents[1] / "sprint2" / "hospital_briefs" / "hospital_admin_erp.json"


def test_hospital_detection_is_deterministic_for_same_input():
    payload = json.loads(BRIEF_FILE.read_text(encoding="utf-8"))
    brief = BriefInput(**payload["brief"])

    d1 = detect_domain(brief).model_dump()
    d2 = detect_domain(brief).model_dump()

    assert d1 == d2
