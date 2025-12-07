# apps/api/tests/test_dda_detector.py
"""
Unit tests for L1 DDA detector.

Tests domain detection, journey detection, domain hints, and determinism.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Add apps/api to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dda.detector import detect_domain, detect_domain_from_brief, detect_journey
from dda.models import BriefInput


def test_hospital_detection_basic():
    """Test basic hospital domain detection from a typical brief."""
    brief = BriefInput(
        title="Hospital Management System",
        scope=(
            "Patients book appointments with doctors, get lab tests, and receive bills. "
            "The system manages patient records and prescriptions."
        ),
    )

    dp = detect_domain(brief)

    assert dp.domain.lower().startswith("hospital")
    assert dp.ontology_ref == "hospital-v1"
    assert dp.confidence > 0.0
    assert "patient" in [e.lower() for e in dp.evidence]


def test_journey_detection_opd_labs_ipd_billing():
    """Test journey detection for OPD, Labs, IPD, and Billing based on verbs."""
    # OPD-focused brief
    brief_opd = BriefInput(
        title="OPD Booking",
        scope="Patients book and reschedule appointments to visit doctors in OPD.",
    )
    dp_opd = detect_domain(brief_opd)
    assert dp_opd.journey == "opd"

    # Labs-focused brief
    brief_labs = BriefInput(
        title="Lab Tests",
        scope="Doctors order lab tests, samples are collected, and lab reports are generated.",
    )
    dp_labs = detect_domain(brief_labs)
    assert dp_labs.journey == "labs"

    # IPD-focused brief (new test)
    brief_ipd = BriefInput(
        title="Inpatient Management",
        scope="Patients are admitted to wards, assigned beds, and discharged after treatment.",
    )
    dp_ipd = detect_domain(brief_ipd)
    assert dp_ipd.journey == "ipd"

    # Billing-focused brief
    brief_billing = BriefInput(
        title="Hospital Billing",
        scope="The system generates bills and patients pay their invoices at the counter.",
    )
    dp_billing = detect_domain(brief_billing)
    assert dp_billing.journey == "billing"


def test_domain_hint_overrides_keywords():
    """Test that domain_hint takes precedence over keyword matching."""
    # Even if text mentions hospital-like words, forcing a different hint
    brief = BriefInput(
        title="Generic System",
        scope="Some generic scope text with patients and doctors.",
        domain_hint="hospital",
    )

    dp = detect_domain(brief)

    assert dp.domain.lower().startswith("hospital")
    assert dp.confidence >= 0.9  # high confidence due to hint
    assert "domain_hint" in dp.rationale.lower()


def test_detection_is_deterministic():
    """Test that same input always produces identical output."""
    brief = BriefInput(
        title="Hospital Management System",
        scope="Patients book appointments with doctors and receive lab test reports and bills.",
    )

    dp1 = detect_domain(brief)
    dp2 = detect_domain(brief)

    # Use dict/model_dump comparison to ensure full determinism
    try:
        d1 = dp1.model_dump()
        d2 = dp2.model_dump()
    except AttributeError:
        # Fallback for Pydantic v1
        d1 = dp1.dict()
        d2 = dp2.dict()

    assert d1 == d2


def test_school_detection_basic():
    """Test basic school domain detection from a typical brief."""
    brief = BriefInput(
        title="School Management System",
        scope=(
            "Students, teachers and admins manage classes, attendance, "
            "exams and fee payments."
        ),
    )

    dp = detect_domain(brief)

    assert dp.domain.lower().startswith("school")
    assert dp.ontology_ref == "school-v1"
    assert dp.confidence > 0.0
    assert "student" in [e.lower() for e in dp.evidence]


def test_school_journey_detection():
    """Test journey detection for School domain: admissions, academics, fees."""
    # Admissions-focused brief
    brief_admissions = BriefInput(
        title="School Admissions",
        scope="New students apply and enroll in the school.",
    )
    dp_admissions = detect_domain(brief_admissions)
    assert dp_admissions.journey == "admissions"

    # Academics-focused brief
    brief_academics = BriefInput(
        title="School Academics",
        scope="Students attend classes, take exams, and receive grades and marks.",
    )
    dp_academics = detect_domain(brief_academics)
    assert dp_academics.journey == "academics"

    # Fees-focused brief
    brief_fees = BriefInput(
        title="School Fees",
        scope="Students pay tuition fees and receive invoices.",
    )
    dp_fees = detect_domain(brief_fees)
    assert dp_fees.journey == "fees"


def test_ecommerce_detection_basic():
    """Test basic e-commerce domain detection from a typical brief."""
    brief = BriefInput(
        title="E-commerce Platform",
        scope=(
            "Customers browse products, add items to cart, place orders at checkout, "
            "and track delivery. Sellers manage product listings and fulfill orders."
        ),
    )

    dp = detect_domain(brief)

    assert dp.domain.lower() == "e-commerce platform"
    assert dp.ontology_ref == "ecommerce-v1"
    assert dp.confidence > 0.0
    assert "product" in [e.lower() for e in dp.evidence] or "customer" in [e.lower() for e in dp.evidence]


def test_ecommerce_journey_detection():
    """Test journey detection for E-commerce domain: browsing, checkout, postpurchase."""
    # Browsing-focused brief
    brief_browsing = BriefInput(
        title="Product Catalog",
        scope="Customers browse and search the product catalog with filters.",
    )
    dp_browsing = detect_domain(brief_browsing)
    assert dp_browsing.journey == "browsing"

    # Checkout-focused brief
    brief_checkout = BriefInput(
        title="Shopping Cart",
        scope="Customers add items to cart and place orders at checkout.",
    )
    dp_checkout = detect_domain(brief_checkout)
    assert dp_checkout.journey == "checkout"

    # Post-purchase focused brief
    brief_postpurchase = BriefInput(
        title="Order Tracking",
        scope="Customers track delivery status and request refunds or returns.",
    )
    dp_postpurchase = detect_domain(brief_postpurchase)
    assert dp_postpurchase.journey == "postpurchase"


def test_detect_domain_from_brief_hospital_scoring():
    """Keyword scoring should pick hospital when patient/doctor terms appear."""
    brief_text = "Patients can book appointments with doctors in the hospital OPD."
    result = detect_domain_from_brief(brief_text)

    assert result.domain == "hospital"
    assert result.scores["hospital"] >= result.scores["school"]
    assert result.scores["hospital"] >= result.scores["ecommerce"]
    assert 0.0 <= result.confidence <= 1.0


def test_detect_domain_from_brief_school_scoring():
    """Keyword scoring should pick school when student/teacher terms appear."""
    brief_text = "Students and teachers manage classes, exams and attendance."
    result = detect_domain_from_brief(brief_text)

    assert result.domain == "school"
    assert result.scores["school"] > result.scores["hospital"]
    assert result.scores["school"] > result.scores["ecommerce"]


def test_detect_domain_from_brief_fallback():
    """When no keywords are present, fallback domain should still be returned."""
    brief_text = "This is a very generic system with no clear context."
    result = detect_domain_from_brief(brief_text)

    assert result.domain in {"hospital"}
    assert 0.0 <= result.confidence <= 1.0

