from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dda.detector import detect_domain
from dda.models import BriefInput


BRIEF_FILE = Path(__file__).resolve().parents[1] / "sprint2" / "cross_domain_briefs" / "ecommerce_checkout.json"


def test_ecommerce_brief_not_misclassified_as_hospital():
    payload = json.loads(BRIEF_FILE.read_text(encoding="utf-8"))
    brief = BriefInput(**payload["brief"])

    dp = detect_domain(brief)
    assert dp.domain_id == "ecommerce"
    assert dp.domain_id != "hospital"
