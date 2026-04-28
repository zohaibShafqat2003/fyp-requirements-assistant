from __future__ import annotations

from maf.agents.business_analyst import generate_stories
from maf.agents.system_analyst import build_context_pack

from ._system_analyst_fixtures import hospital_inputs


def _story_keyword_coverage(stories: list[dict], keywords: set[str]) -> int:
    count = 0
    for story in stories:
        text = " ".join(
            [
                str(story.get("journey") or ""),
                str(story.get("title") or ""),
                str(story.get("story") or ""),
            ]
        ).lower()
        if any(keyword in text for keyword in keywords):
            count += 1
    return count


def test_sprint4_step14_downstream_ba_story_specificity_improves_from_context_pack():
    payload = hospital_inputs()

    improved_pack = build_context_pack(**payload)

    baseline_like_pack = {
        "domain": "hospital",
        "main_goals": [
            "Efficient patient registration and management",
            "Robust administration and audit capabilities",
        ],
        "key_personas": [
            "Patient",
            "Doctor",
            "Nurse",
            "Receptionist",
            "Lab Technician",
            "Pharmacist",
            "Billing Officer",
            "Hospital Admin",
        ],
        "core_journeys": [
            "core_workflow",
            "record_management",
            "reporting_analytics",
            "identity_and_access_management",
            "notifications_and_alerts",
            "data_retention_and_archival",
        ],
        "risks": ["Data privacy breaches"],
        "assumptions": ["Staff will receive training"],
        "rag_hit_ids": [],
        "rag_hit_titles": [],
        "rag_manifest_hash": None,
        "version": 1,
    }

    baseline_stories = generate_stories(
        context_pack=baseline_like_pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=baseline_like_pack["rag_hit_ids"],
    )
    improved_stories = generate_stories(
        context_pack=improved_pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=improved_pack.get("rag_hit_ids") or [],
    )

    baseline_journeys = {str(s.get("journey") or "") for s in baseline_stories}
    improved_journeys = {str(s.get("journey") or "") for s in improved_stories}

    hospital_target_journeys = {
        "appointment_management",
        "patient_monitoring",
        "clinical_recording",
        "lab_management",
        "prescription_management",
        "transaction_processing",
    }

    assert len(improved_journeys.intersection(hospital_target_journeys)) >= 5
    assert len(improved_journeys.intersection(hospital_target_journeys)) > len(
        baseline_journeys.intersection(hospital_target_journeys)
    )

    keywords = {"appointment", "clinical", "lab", "prescription", "billing", "insurance"}
    assert _story_keyword_coverage(improved_stories, keywords) > _story_keyword_coverage(
        baseline_stories, keywords
    )
