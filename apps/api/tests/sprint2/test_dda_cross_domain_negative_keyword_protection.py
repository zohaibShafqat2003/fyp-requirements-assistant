from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dda.detector import detect_domain_from_brief


def test_negative_keywords_reduce_hospital_over_detection():
    finance_text = "loan underwriting repayment schedule investor account statement"
    ecommerce_text = "shopping cart checkout shipment order fulfillment"

    r_fin = detect_domain_from_brief(finance_text)
    r_ecom = detect_domain_from_brief(ecommerce_text)

    assert r_fin.domain != "hospital"
    assert r_ecom.domain == "ecommerce"
