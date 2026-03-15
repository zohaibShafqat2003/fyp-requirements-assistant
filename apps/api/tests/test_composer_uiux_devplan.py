# -*- coding: utf-8 -*-
"""
Unit tests for UIUX spec and DevPlan spec composers.
Validates that pipeline state (uiux_pack, dev_plan) renders to meaningful Markdown.
"""

from composer.uiux_spec import compose_uiux_spec
from composer.devplan_spec import compose_devplan_spec


# ── Helpers ──────────────────────────────────────────────────────────────────

def _sample_uiux_pack() -> dict:
    return {
        "information_architecture": {
            "sections": [
                {"name": "Dashboard", "purpose": "Main landing page with summary metrics"},
                {"name": "Patient Records", "purpose": "CRUD for patient demographics"},
            ],
            "navigation": ["Top nav bar", "Side menu", "Breadcrumb trail"],
        },
        "screens": [
            {
                "name": "Patient Registration Form",
                "purpose": "Capture new patient demographic data",
                "journey": "patient_registration",
                "components": ["TextInput", "DatePicker", "SubmitButton"],
                "derived_from_story_ids": ["ST-001", "ST-002"],
                "ui_acceptance_criteria": [
                    "All mandatory fields validated before submit",
                    "Duplicate patient warning shown inline",
                ],
                "states": {
                    "loading": "Spinner while fetching dropdown options",
                    "error": "Red banner with field-level errors",
                    "success": "Redirect to patient detail page",
                },
                "permissions_required": ["Clerk", "Doctor"],
            },
            {
                "name": "Appointment Calendar",
                "purpose": "View and book appointments",
                "journey": "appointment_scheduling",
                "components": ["Calendar", "TimeSlotPicker", "BookButton"],
                "derived_from_story_ids": ["ST-003"],
                "ui_acceptance_criteria": [
                    "Available slots highlighted in green",
                    "Double-booking blocked with error message",
                ],
                "states": {},
                "permissions_required": ["Patient", "Clerk"],
            },
        ],
        "design_tokens": {
            "colors": ["Primary: #1E88E5", "Secondary: #43A047", "Error: #E53935"],
            "typography": ["Font family: Inter", "Body: 14px", "Heading: 24px bold"],
            "spacing": ["Base unit: 8px", "Card padding: 16px"],
        },
        "ui_acceptance_criteria": {
            "accessibility": [
                "All interactive elements reachable via keyboard",
                "Colour contrast ratio ≥ 4.5:1",
            ],
            "responsive": [
                "Layout adapts from 320px to 1920px viewport",
            ],
        },
        "risks": [
            "Complex forms may overwhelm users on mobile devices",
            "Calendar component may have performance issues with > 500 slots",
        ],
    }


def _sample_dev_plan() -> dict:
    return {
        "architecture_notes": [
            "Modular monolith with clear module boundaries",
            "Event-driven audit logging via domain events",
        ],
        "api_endpoints": [
            {
                "resource": "patients",
                "method": "GET",
                "path": "/v1/patients",
                "purpose": "List patients with filtering",
                "authz": ["Doctor", "Clerk"],
                "request_schema": {"page": "int", "limit": "int"},
                "response_schema": {"patients": "Patient[]", "total": "int"},
            },
            {
                "resource": "patients",
                "method": "POST",
                "path": "/v1/patients",
                "purpose": "Register new patient",
                "authz": ["Clerk"],
                "request_schema": {"name": "string", "dob": "date"},
                "response_schema": {"id": "uuid", "name": "string"},
            },
            {
                "resource": "appointments",
                "method": "POST",
                "path": "/v1/appointments",
                "purpose": "Book appointment",
                "authz": ["Patient", "Clerk"],
                "request_schema": {},
                "response_schema": {},
            },
        ],
        "data_models": [
            {
                "name": "Patient",
                "key_fields": ["id"],
                "fields": [
                    {"name": "id", "type": "uuid", "constraints": ["NOT NULL", "PRIMARY KEY"]},
                    {"name": "name", "type": "string", "constraints": ["NOT NULL"]},
                    {"name": "dob", "type": "date", "constraints": []},
                ],
                "relations": [
                    {"target": "Appointment", "type": "one-to-many", "foreign_key": "patient_id"},
                ],
            },
        ],
        "tasks": [
            {
                "id": "T-DB",
                "title": "Database schema migration",
                "category": "infrastructure",
                "depends_on": [],
                "story_ids": ["ST-001", "ST-002", "ST-003"],
            },
            {
                "id": "T-API",
                "title": "REST API endpoints",
                "category": "backend",
                "depends_on": ["T-DB"],
                "story_ids": ["ST-001", "ST-002"],
            },
        ],
        "non_functional_plan": [
            "All endpoints return responses within 500ms at P95",
        ],
        "nfr_controls": [
            {
                "category": "security",
                "requirement": "Authentication required for all endpoints",
                "controls": ["JWT bearer token validation", "RBAC middleware"],
            },
            {
                "category": "audit",
                "requirement": "All mutations logged",
                "controls": ["Audit log table", "Event-driven capture"],
            },
        ],
        "ui_contracts": [
            {
                "screen_name": "Patient Registration Form",
                "derived_from_story_ids": ["ST-001"],
                "api_calls": [
                    {"method": "POST", "path": "/v1/patients", "purpose": "Create patient"},
                ],
                "permissions_required": ["Clerk"],
                "audit_events_emitted": ["patient.created"],
            },
        ],
        "error_envelope": {
            "ok": False,
            "error": {"code": "string", "message": "string", "details": {}},
        },
        "deployment_notes": [
            "Single ECS service behind ALB",
            "PostgreSQL RDS Multi-AZ",
        ],
    }


# ── UIUX Spec Tests ─────────────────────────────────────────────────────────

def test_uiux_spec_contains_header():
    md = compose_uiux_spec(_sample_uiux_pack()).decode("utf-8")
    assert "# UI/UX Specification (Draft)" in md


def test_uiux_spec_contains_ia_sections():
    md = compose_uiux_spec(_sample_uiux_pack()).decode("utf-8")
    assert "Dashboard" in md
    assert "Patient Records" in md
    assert "## 1. Information Architecture" in md


def test_uiux_spec_contains_screens():
    md = compose_uiux_spec(_sample_uiux_pack()).decode("utf-8")
    assert "Patient Registration Form" in md
    assert "Appointment Calendar" in md
    assert "## 2. Screens" in md
    assert "2 screen(s)" in md


def test_uiux_spec_groups_by_journey():
    md = compose_uiux_spec(_sample_uiux_pack()).decode("utf-8")
    assert "Journey: Patient Registration" in md
    assert "Journey: Appointment Scheduling" in md


def test_uiux_spec_contains_design_tokens():
    md = compose_uiux_spec(_sample_uiux_pack()).decode("utf-8")
    assert "## 3. Design Tokens" in md
    assert "#1E88E5" in md
    assert "Inter" in md


def test_uiux_spec_contains_global_acs():
    md = compose_uiux_spec(_sample_uiux_pack()).decode("utf-8")
    assert "## 4. Global UI Acceptance Criteria" in md
    assert "keyboard" in md


def test_uiux_spec_contains_risks():
    md = compose_uiux_spec(_sample_uiux_pack()).decode("utf-8")
    assert "## 5. UIUX Risks" in md
    assert "mobile devices" in md


def test_uiux_spec_screen_details():
    md = compose_uiux_spec(_sample_uiux_pack()).decode("utf-8")
    # Components
    assert "TextInput" in md
    # Story traceability
    assert "ST-001" in md
    # Permissions
    assert "Clerk" in md
    # UI ACs
    assert "mandatory fields" in md
    # States
    assert "Spinner" in md


def test_uiux_spec_empty_pack():
    md = compose_uiux_spec(None).decode("utf-8")
    assert "No UIUX pack was generated" in md


def test_uiux_spec_deterministic():
    pack = _sample_uiux_pack()
    assert compose_uiux_spec(pack) == compose_uiux_spec(pack)


# ── DevPlan Spec Tests ───────────────────────────────────────────────────────

def test_devplan_spec_contains_header():
    md = compose_devplan_spec(_sample_dev_plan()).decode("utf-8")
    assert "# Development Plan (Draft)" in md


def test_devplan_spec_contains_arch_notes():
    md = compose_devplan_spec(_sample_dev_plan()).decode("utf-8")
    assert "## 1. Architecture Notes" in md
    assert "Modular monolith" in md


def test_devplan_spec_contains_endpoints():
    md = compose_devplan_spec(_sample_dev_plan()).decode("utf-8")
    assert "## 2. API Endpoints" in md
    assert "3 endpoint(s)" in md
    assert "`GET`" in md
    assert "`POST`" in md
    assert "/v1/patients" in md
    assert "/v1/appointments" in md


def test_devplan_spec_endpoints_grouped_by_resource():
    md = compose_devplan_spec(_sample_dev_plan()).decode("utf-8")
    assert "### Resource: `patients`" in md
    assert "### Resource: `appointments`" in md


def test_devplan_spec_contains_data_models():
    md = compose_devplan_spec(_sample_dev_plan()).decode("utf-8")
    assert "## 3. Data Models" in md
    assert "`Patient`" in md
    assert "uuid" in md
    assert "→ `Appointment`" in md


def test_devplan_spec_contains_tasks():
    md = compose_devplan_spec(_sample_dev_plan()).decode("utf-8")
    assert "## 4. Development Tasks" in md
    assert "T-DB" in md
    assert "T-API" in md
    assert "depends on: T-DB" in md
    assert "stories: ST-001" in md


def test_devplan_spec_contains_nfr_controls():
    md = compose_devplan_spec(_sample_dev_plan()).decode("utf-8")
    assert "## 5. Non-Functional Requirements" in md
    assert "JWT bearer token" in md
    assert "Audit log table" in md


def test_devplan_spec_contains_ui_contracts():
    md = compose_devplan_spec(_sample_dev_plan()).decode("utf-8")
    assert "## 6. UI Contracts" in md
    assert "Patient Registration Form" in md
    assert "patient.created" in md


def test_devplan_spec_contains_error_envelope():
    md = compose_devplan_spec(_sample_dev_plan()).decode("utf-8")
    assert "## 7. Error Envelope" in md
    assert '"code"' in md


def test_devplan_spec_contains_deployment_notes():
    md = compose_devplan_spec(_sample_dev_plan()).decode("utf-8")
    assert "## 8. Deployment Notes" in md
    assert "ECS" in md
    assert "PostgreSQL" in md


def test_devplan_spec_empty():
    md = compose_devplan_spec(None).decode("utf-8")
    assert "No DevPlan was generated" in md


def test_devplan_spec_deterministic():
    plan = _sample_dev_plan()
    assert compose_devplan_spec(plan) == compose_devplan_spec(plan)
