# -*- coding: utf-8 -*-
from composer.leaddev_engineering_spec import compose_leaddev_engineering_spec


def test_leaddev_engineering_spec_contains_required_sections() -> None:
    stories = [
        {
            "id": "story_abc12345",
            "title": "Doctor Views Patient",
            "persona": "Doctor",
            "journey": "patient_onboarding",
            "entities": ["Patient"],
            "trace_hints": {"api_hints": ["patients"], "entity_hints": ["Patient"]},
        }
    ]
    uiux_pack = {
        "screens": [
            {
                "name": "Patient Profile Screen",
                "derived_from_story_ids": ["story_abc12345"],
            }
        ]
    }
    dev_plan = {
        "architecture_notes": ["Hexagonal API with service layer."],
        "api_endpoints": [
            {
                "resource": "patients",
                "method": "GET",
                "path": "/v1/patients/{id}",
                "purpose": "Fetch patient details.",
                "authz": ["Doctor"],
                "request_schema": {},
                "response_schema": {"id": "string"},
                "derived_from_story_ids": ["story_abc12345"],
            }
        ],
        "data_models": [
            {
                "name": "Patient",
                "key_fields": ["id"],
                "fields": [{"name": "id", "type": "uuid", "constraints": ["PRIMARY KEY"]}],
                "relations": [],
            }
        ],
        "tasks": [{"id": "task_patient_api", "title": "Implement patient API", "category": "feature", "depends_on": [], "story_ids": ["story_abc12345"]}],
        "nfr_controls": [{"category": "security", "requirement": "RBAC", "controls": ["JWT"]}],
        "ui_contracts": [
            {
                "screen_name": "Patient Profile Screen",
                "derived_from_story_ids": ["story_abc12345"],
                "permissions_required": ["Doctor"],
                "api_calls": [{"method": "GET", "path": "/v1/patients/{id}", "purpose": "Fetch patient details"}],
                "audit_events_emitted": ["patient_viewed"],
            }
        ],
        "error_envelope": {"code": "string", "message": "string"},
        "deployment_notes": ["Kubernetes deployment with autoscaling."],
    }

    md = compose_leaddev_engineering_spec(
        dev_plan=dev_plan,
        stories=stories,
        uiux_pack=uiux_pack,
    ).decode("utf-8")

    assert "# Lead Developer Engineering Specification" in md
    assert "## 2. API Specification" in md
    assert "## 3. Data Models" in md
    assert "## 4. Story-to-Technical Traceability" in md
    assert "## 5. Development Tasks" in md
    assert "## 6. Non-Functional Controls" in md
    assert "## 7. UI Contracts" in md
    assert "## 8. Error Envelope" in md
    assert "## 9. Deployment Notes" in md
