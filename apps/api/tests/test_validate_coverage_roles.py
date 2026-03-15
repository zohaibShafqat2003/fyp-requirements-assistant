# -*- coding: utf-8 -*-
from __future__ import annotations

from validate.coverage import compute_coverage
from validate.models import StoryForValidation


def test_compute_coverage_prefers_expected_roles_over_ontology():
    stories = [
        StoryForValidation(
            id="story-001",
            title="Coordinator updates care plan",
            story="As a Care Coordinator, I want to update care plans.",
            persona="Care Coordinator",
            journey="care_plan",
            objective="Keep plans current",
            ac=["Coordinator can save updates"],
            tags=["functional"],
        )
    ]

    result = compute_coverage(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        expected_journeys=["care_plan"],
        expected_roles=["Care Coordinator", "Patient"],
    )

    assert "Care Coordinator" in result.summary.roles_covered
    assert "Patient" in result.summary.roles_missing

    role_gap_ids = {g.id for g in result.gaps if g.type == "role"}
    assert role_gap_ids == {"Patient"}


def test_compute_coverage_uses_ontology_when_expected_roles_absent():
    stories = [
        StoryForValidation(
            id="story-002",
            title="Patient books appointment",
            story="As a Patient, I want to book an appointment.",
            persona="Patient",
            journey="appointment_booking",
            objective="Schedule visit",
            ac=["Patient confirms slot"],
            tags=["functional"],
        )
    ]

    result = compute_coverage(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        expected_journeys=["appointment_booking"],
    )

    assert "patient" in result.summary.roles_covered
