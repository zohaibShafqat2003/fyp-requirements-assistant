# -*- coding: utf-8 -*-
from composer.leaddev_engineering_spec import compose_leaddev_engineering_spec
from composer.leaddev_traceability import (
    build_traceability_summary,
    build_story_technical_traceability,
    collect_devplan_story_ids,
)


def _sample_stories() -> list[dict]:
    return [
        {
            "id": "story_1",
            "title": "Doctor Views Patient",
            "persona": "Doctor",
            "journey": "patient_monitoring",
            "entities": ["Patient"],
            "trace_hints": {"entity_hints": ["Patient"]},
        }
    ]


def _sample_dev_plan() -> dict:
    return {
        "api_endpoints": [
            {
                "resource": "patients",
                "method": "GET",
                "path": "/v1/patients/{id}",
                "authz": ["Doctor"],
                # Intentionally empty; endpoint should still match via UI contract api_calls.
                "derived_from_story_ids": [],
            }
        ],
        "data_models": [{"name": "Patient", "fields": []}],
        "tasks": [{"id": "task_1", "story_ids": ["story_1"]}],
        "ui_contracts": [
            {
                "screen_name": "Patient Profile",
                "derived_from_story_ids": ["story_1"],
                "permissions_required": ["Doctor"],
                "audit_events_emitted": ["patient_viewed"],
                "api_calls": [{"method": "GET", "path": "/v1/patients/{id}"}],
            }
        ],
    }


def test_traceability_summary_source_check_aligned() -> None:
    result = build_traceability_summary(stories=_sample_stories(), dev_plan=_sample_dev_plan(), uiux_pack=None)
    assert result["source_check"]["story_id_source_aligned"] is True
    assert result["source_check"]["missing_from_input"] == []


def test_traceability_story_ids_match_devplan() -> None:
    rows = build_story_technical_traceability(
        stories=_sample_stories(),
        dev_plan=_sample_dev_plan(),
        uiux_pack=None,
    )
    row_ids = {str(row.get("story_id") or "") for row in rows}
    devplan_ids = collect_devplan_story_ids(_sample_dev_plan())
    assert devplan_ids.issubset(row_ids)


def test_traceability_uses_ui_contracts_first() -> None:
    rows = build_story_technical_traceability(
        stories=_sample_stories(),
        dev_plan=_sample_dev_plan(),
        uiux_pack=None,
    )
    assert len(rows) == 1
    row = rows[0]
    assert row["story_id"] == "story_1"
    assert "Patient Profile" in row["screens"]
    assert "patient_viewed" in row["audit_events"]
    assert "Doctor" in row["permissions"]
    assert "GET /v1/patients/{id}" in row["endpoints"]


def test_engineering_spec_contains_traceability_summary_blocks() -> None:
    md = compose_leaddev_engineering_spec(
        dev_plan=_sample_dev_plan(),
        stories=_sample_stories(),
        uiux_pack=None,
    ).decode("utf-8")
    assert "### 4.0 Traceability Source Check" in md
    assert "### 4.1 Traceability Coverage Summary" in md
    assert "### 4.2 Story Mapping Table" in md


def test_engineering_spec_uses_shared_traceability_summary(monkeypatch) -> None:
    def _fake_summary(*, stories, dev_plan, uiux_pack=None):  # noqa: ARG001
        return {
            "source_check": {
                "input_story_count": 9,
                "devplan_story_count": 8,
                "story_id_source_aligned": False,
                "missing_from_input": ["story_x"],
            },
            "trace_row_count": 7,
            "rows_with_endpoint_mapping": 6,
            "rows_with_models": 5,
            "rows_with_screen_mapping": 4,
            "rows_with_permission_mapping": 3,
            "rows_with_audit_mapping": 2,
            "unresolved_ui_call_count": 1,
        }

    monkeypatch.setattr("composer.leaddev_engineering_spec.build_traceability_summary", _fake_summary)

    md = compose_leaddev_engineering_spec(
        dev_plan=_sample_dev_plan(),
        stories=_sample_stories(),
        uiux_pack=None,
    ).decode("utf-8")

    assert "- Input story count: 9" in md
    assert "- DevPlan story count: 8" in md
    assert "- Story source aligned: false" in md
    assert "- Stories mapped: 7" in md
    assert "- Stories with endpoint mapping: 6/7" in md
    assert "- Stories with data model mapping: 5/7" in md
    assert "- Unresolved UI calls: 1" in md


def test_unresolved_ui_calls_deduped_after_normalization() -> None:
    stories = _sample_stories()
    dev_plan = {
        "api_endpoints": [],
        "data_models": [{"name": "Patient", "fields": []}],
        "tasks": [{"id": "task_1", "story_ids": ["story_1"]}],
        "ui_contracts": [
            {
                "screen_name": "Patient Profile",
                "derived_from_story_ids": ["story_1"],
                "permissions_required": ["Doctor"],
                "audit_events_emitted": [],
                "api_calls": [
                    {"method": "get", "path": "/patients/{patient_id}"},
                    {"method": "GET", "path": "/v1/patients/{id}"},
                ],
            }
        ],
    }
    summary = build_traceability_summary(stories=stories, dev_plan=dev_plan, uiux_pack=None)
    assert isinstance(summary["unresolved_ui_calls"], list)
    assert len(summary["unresolved_ui_calls"]) == 1
    assert summary["unresolved_ui_call_count"] == 1
    first = summary["unresolved_ui_calls"][0]
    assert set(first.keys()) >= {"method", "path", "screen_id", "screen_name", "contract_id"}


def test_unresolved_ui_calls_zero_when_normalized_endpoint_exists() -> None:
    stories = _sample_stories()
    dev_plan = {
        "api_endpoints": [
            {
                "resource": "patients",
                "method": "GET",
                "path": "/v1/patients/{id}",
                "authz": ["Doctor"],
            }
        ],
        "data_models": [{"name": "Patient", "fields": []}],
        "tasks": [{"id": "task_1", "story_ids": ["story_1"]}],
        "ui_contracts": [
            {
                "screen_name": "Patient Profile",
                "derived_from_story_ids": ["story_1"],
                "permissions_required": ["Doctor"],
                "audit_events_emitted": [],
                "api_calls": [{"method": "GET", "path": "/patients/{patientId}"}],
            }
        ],
    }
    summary = build_traceability_summary(stories=stories, dev_plan=dev_plan, uiux_pack=None)
    assert summary["unresolved_ui_call_count"] == 0
    assert summary["unresolved_ui_calls"] == []


def test_unresolved_ui_calls_resolve_with_alias_map() -> None:
    stories = _sample_stories()
    dev_plan = {
        "api_endpoints": [
            {
                "resource": "audit-logs",
                "method": "GET",
                "path": "/v1/audit-logs/query",
                "authz": ["Hospital Admin"],
            }
        ],
        "data_models": [{"name": "AuditLogs", "fields": []}],
        "tasks": [{"id": "task_1", "story_ids": ["story_1"]}],
        "ui_contracts": [
            {
                "screen_name": "Audit Console",
                "derived_from_story_ids": ["story_1"],
                "permissions_required": ["Hospital Admin"],
                "audit_events_emitted": [],
                "api_calls": [{"method": "GET", "path": "/v1/audit/logs/query"}],
                "contract_id": "uic_1",
                "screen_id": "scr_1",
            }
        ],
    }
    summary = build_traceability_summary(stories=stories, dev_plan=dev_plan, uiux_pack=None)
    assert summary["unresolved_ui_call_count"] == 0
