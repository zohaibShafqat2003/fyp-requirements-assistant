# -*- coding: utf-8 -*-
"""

Unit tests for L5 Composer traceability matrix and API spec generation.

Validates deterministic sorting and format consistency.

"""



from composer.traceability import export_traceability_csv, build_traceability_summary, assert_trace_health

from composer.api_spec import compose_api_spec

from composer.srs import compose_srs

from orchestrator.state import StorySet, ContextPack

from validate.models import QualityReport

from schemas import Story





def _sample_story_set() -> StorySet:

    """Create a sample story set for testing."""

    s1 = Story(

        id="story-001",

        title="Book appointment with doctor",

        persona="Patient",

        journey="appointment booking",

        story="As a Patient, I want to book an appointment...",

        objective="Enable patients to schedule appointments",

        flow=["Login", "Select doctor", "Choose time", "Confirm"],

        ac=["Patient can view available slots", "Patient can confirm booking"],

        tags=["functional"],

    )

    s2 = Story(

        id="story-002",

        title="View lab report",

        persona="Patient",

        journey="labs",

        story="As a Patient, I want to view my lab reports online...",

        objective="Provide patients access to lab results",

        flow=["Login", "Navigate to labs", "View report"],

        ac=["Patient can open PDF report"],

        tags=["functional", "security"],

    )

    return StorySet(stories=[s2, s1])  # Intentionally out of order





def test_traceability_csv_not_empty_and_has_header():

    """Test that traceability CSV has proper header row."""

    story_set = _sample_story_set()

    csv_bytes = export_traceability_csv(story_set)

    text = csv_bytes.decode("utf-8")

    

    lines = text.splitlines()

    assert len(lines) > 0

    

    # First row should be header

    header = lines[0]

    assert "story_id" in header

    assert "title" in header

    assert "persona" in header

    assert "journey" in header

    assert "nfr_tags" in header

    assert "acceptance_criteria" in header





def test_traceability_csv_deterministic():

    """Test that traceability CSV is deterministic (same input = same output)."""

    story_set_1 = _sample_story_set()

    story_set_2 = _sample_story_set()

    

    csv_bytes_1 = export_traceability_csv(story_set_1)

    csv_bytes_2 = export_traceability_csv(story_set_2)

    

    assert csv_bytes_1 == csv_bytes_2





def test_traceability_csv_sorted_by_id():

    """Test that stories in CSV are sorted by story_id."""

    story_set = _sample_story_set()

    csv_bytes = export_traceability_csv(story_set)

    text = csv_bytes.decode("utf-8")

    

    lines = text.splitlines()[1:]  # Skip header

    story_ids = [line.split(",")[0] for line in lines if line]

    

    # Should be sorted

    assert story_ids == sorted(story_ids)


def test_traceability_uses_api_endpoints_key():

    """Traceability should link endpoints from api_endpoints (canonical dev-plan key)."""

    story_set = _sample_story_set()

    dev_plan = {

        "api_endpoints": [

            {

                "endpoint_id": "ep-1",

                "method": "GET",

                "path": "/appointments",

                "derived_from_story_ids": ["story-001"],

            }

        ],

        "tasks": [],

    }

    summary = build_traceability_summary(story_set, uiux_pack={}, dev_plan=dev_plan)

    assert summary["endpoints"] == 1

    assert summary["partial_trace"] >= 1

    rows = export_traceability_csv(story_set, uiux_pack={}, dev_plan=dev_plan).decode("utf-8").splitlines()[1:]

    parsed = [line.split(",") for line in rows if line]

    warnings = assert_trace_health(parsed, dev_plan=dev_plan, story_set_size=len(story_set.stories))

    assert "traceability_zero_endpoint_links_despite_endpoints_present" not in warnings





def test_api_spec_is_deterministic():

    """Test that API spec generation is deterministic."""

    story_set = _sample_story_set()

    spec1 = compose_api_spec(story_set)

    spec2 = compose_api_spec(story_set)

    assert spec1 == spec2





def test_api_spec_contains_resources():

    """Test that API spec contains inferred resources."""

    story_set = _sample_story_set()

    spec_bytes = compose_api_spec(story_set)

    spec_text = spec_bytes.decode("utf-8")

    

    # Should have header

    assert "# API Specification (Draft)" in spec_text

    

    # Should infer resources from journeys

    # "appointment booking" -> "appointment_bookings"

    # "labs" -> "labs"

    assert "Resource:" in spec_text



    # Must NOT collapse everything to generic "resources"

    assert "`resources`" not in spec_text, (

        "All journeys collapsed to generic 'resources' – "

        "separator handling likely broken"

    )





def test_api_spec_snake_case_journeys():

    """Test that snake_case journeys (real pipeline format) produce distinct resources."""

    stories = []

    journeys = [

        "patient_registration",

        "appointment_scheduling",

        "prescription_management",

        "billing_and_invoicing",

        "lab_results",

    ]

    for i, j in enumerate(journeys):

        stories.append(Story(

            id=f"story-{i:03d}",

            title=f"{j.replace('_', ' ').title()}: Doctor – manage",

            persona="Doctor",

            journey=j,

            story=f"As a Doctor, I want to manage {j.replace('_', ' ')}...",

            objective=f"Enable Doctor to manage {j.replace('_', ' ')}.",

            flow=["Step 1", "Step 2"],

            ac=[f"Doctor can view {j.replace('_', ' ')} records"],

            tags=["functional"],

        ))

    story_set = StorySet(stories=stories)

    spec_bytes = compose_api_spec(story_set)

    spec_text = spec_bytes.decode("utf-8")



    # Each journey must produce its own resource section

    assert spec_text.count("## Resource:") == len(journeys), (

        f"Expected {len(journeys)} resources, got {spec_text.count('## Resource:')}"

    )



    # Must NOT collapse to generic "resources"

    assert "`resources`" not in spec_text



    # Specific resources should appear (filler words like 'management' dropped)

    assert "patient_registrations" in spec_text

    assert "appointment_schedulings" in spec_text

    assert "prescriptions" in spec_text        # 'management' dropped → single word

    assert "lab_results" in spec_text           # both words kept

    assert "billing_invoicings" in spec_text    # 'and' dropped





def test_api_spec_infers_methods():

    """Test that API spec infers HTTP methods from story verbs."""

    s1 = Story(

        id="story-001",

        title="Create new appointment",

        persona="Patient",

        journey="appointments",

        story="As a Patient, I want to create an appointment...",

        objective="Enable appointment creation",

        flow=["Step 1", "Step 2"],

        ac=["User can submit appointment"],

        tags=["functional"],

    )

    s2 = Story(

        id="story-002",

        title="View appointment details",

        persona="Patient",

        journey="appointments",

        story="As a Patient, I want to view my appointments...",

        objective="Enable appointment viewing",

        flow=["Step 1", "Step 2"],

        ac=["User can see appointment list"],

        tags=["functional"],

    )

    

    story_set = StorySet(stories=[s1, s2])

    spec_bytes = compose_api_spec(story_set)

    spec_text = spec_bytes.decode("utf-8")

    

    # Should infer POST from "create"

    assert "POST" in spec_text

    

    # Should infer GET from "view"

    assert "GET" in spec_text





def test_traceability_csv_joins_ac_with_delimiter():

    """Test that acceptance criteria are joined with || delimiter."""

    story_set = _sample_story_set()

    csv_bytes = export_traceability_csv(story_set)

    text = csv_bytes.decode("utf-8")

    

    # Find the line with story-001 which has 2 ACs

    for line in text.splitlines()[1:]:

        if line.startswith("story-001"):

            # Last column should have ACs joined with ||

            assert " || " in line

            break

    else:

        assert False, "story-001 not found in CSV"





def test_empty_story_set_traceability():

    """Test that empty story set produces valid CSV with just header."""

    story_set = StorySet(stories=[])

    csv_bytes = export_traceability_csv(story_set)

    text = csv_bytes.decode("utf-8")

    

    lines = text.splitlines()

    assert len(lines) == 1  # Just header

    assert "story_id" in lines[0]





def test_empty_story_set_api_spec():

    """Test that empty story set produces valid API spec."""

    story_set = StorySet(stories=[])

    spec_bytes = compose_api_spec(story_set)

    spec_text = spec_bytes.decode("utf-8")

    

    # Should have header even if no resources

    assert "# API Specification (Draft)" in spec_text





# ── api_spec: DevPlan authoritative path ─────────────────────────────────────



def _sample_dev_plan():

    return {

        "api_endpoints": [

            {

                "resource": "patients",

                "method": "GET",

                "path": "/v1/patients",

                "purpose": "List patients",

                "authz": ["Doctor", "Clerk"],

            },

            {

                "resource": "patients",

                "method": "POST",

                "path": "/v1/patients",

                "purpose": "Register patient",

                "authz": ["Clerk"],

            },

            {

                "resource": "appointments",

                "method": "POST",

                "path": "/v1/appointments",

                "purpose": "Book appointment",

                "authz": ["Patient", "Clerk"],

            },

        ],

    }





def test_api_spec_uses_devplan_when_available():

    """When dev_plan has api_endpoints, use those instead of heuristic."""

    story_set = StorySet(stories=[])

    spec_text = compose_api_spec(story_set, dev_plan=_sample_dev_plan()).decode("utf-8")



    # Should use authoritative header (not "Draft")

    assert "# API Specification" in spec_text

    assert "Lead Developer" in spec_text



    # Should have exact endpoint paths

    assert "/v1/patients" in spec_text

    assert "/v1/appointments" in spec_text



    # Should have authz info

    assert "Doctor" in spec_text

    assert "Clerk" in spec_text



    # Resources should be grouped

    assert "Resource: `patients`" in spec_text

    assert "Resource: `appointments`" in spec_text





def test_api_spec_falls_back_to_heuristic_without_devplan():

    """Without dev_plan, should use story-based heuristic."""

    story_set = _sample_story_set()

    spec_text = compose_api_spec(story_set, dev_plan=None).decode("utf-8")

    assert "Draft" in spec_text

    assert "Resource:" in spec_text





def test_api_spec_falls_back_if_devplan_empty_endpoints():

    """dev_plan with empty endpoints should fall back to heuristic."""

    story_set = _sample_story_set()

    spec_text = compose_api_spec(story_set, dev_plan={"api_endpoints": []}).decode("utf-8")

    assert "Draft" in spec_text





# ── SRS: UIUX + DevPlan integration ─────────────────────────────────────────



def _minimal_quality_report():

    return QualityReport(

        story_scores=[],

        global_summary={

            "avg_invest": 0.0,

            "avg_iso": 0.0,

            "status": "warn",

            "thresholds_met": False,

        },

        ambiguity_findings=[],

        recommendations=[],

    )





def _sample_uiux_for_srs():

    return {

        "information_architecture": {

            "sections": [

                {"name": "Dashboard", "purpose": "Overview metrics"},

            ],

            "navigation": ["Top nav"],

        },

        "screens": [

            {

                "name": "Patient Registration Form",

                "purpose": "Register patients",

                "journey": "patient_registration",

                "components": ["TextInput"],

                "derived_from_story_ids": ["ST-001"],

                "ui_acceptance_criteria": ["Mandatory fields validated"],

                "states": {},

                "permissions_required": ["Clerk"],

            },

        ],

        "design_tokens": {

            "colors": ["Primary: #1E88E5"],

            "typography": ["Inter"],

            "spacing": [],

        },

        "ui_acceptance_criteria": {},

        "risks": [],

    }





def _sample_devplan_for_srs():

    return {

        "architecture_notes": ["Modular monolith"],

        "api_endpoints": [

            {"resource": "patients", "method": "GET", "path": "/v1/patients", "purpose": "List patients"},

        ],

        "data_models": [

            {"name": "Patient", "key_fields": ["id"], "fields": [], "relations": []},

        ],

        "nfr_controls": [

            {"category": "security", "requirement": "JWT auth required", "controls": ["Bearer token"]},

        ],

    }





def test_srs_contains_uiux_sections():

    """SRS should include UI requirements when uiux_pack is provided."""

    ctx = ContextPack(domain="hospital")

    story_set = _sample_story_set()

    quality = _minimal_quality_report()



    srs = compose_srs(

        context_pack=ctx, story_set=story_set, quality_report=quality,

        uiux_pack=_sample_uiux_for_srs(),

    ).decode("utf-8")



    assert "## 5. UI / UX Requirements" in srs

    assert "Dashboard" in srs

    assert "Patient Registration Form" in srs

    assert "Screen Inventory" in srs

    assert "#1E88E5" in srs





def test_srs_contains_devplan_sections():

    """SRS should include tech architecture when dev_plan is provided."""

    ctx = ContextPack(domain="hospital")

    story_set = _sample_story_set()

    quality = _minimal_quality_report()



    srs = compose_srs(

        context_pack=ctx, story_set=story_set, quality_report=quality,

        dev_plan=_sample_devplan_for_srs(),

    ).decode("utf-8")



    assert "## 6. Technical Architecture" in srs

    assert "Modular monolith" in srs

    assert "**patients**" in srs  # resource group in API surface summary

    assert "`Patient`" in srs

    assert "JWT auth required" in srs





def test_srs_graceful_without_uiux_devplan():

    """SRS should still work without uiux_pack or dev_plan."""

    ctx = ContextPack(domain="hospital")

    story_set = _sample_story_set()

    quality = _minimal_quality_report()



    srs = compose_srs(

        context_pack=ctx, story_set=story_set, quality_report=quality,

    ).decode("utf-8")



    assert "## 5. UI / UX Requirements" in srs

    assert "No UIUX pack was generated" in srs

    assert "## 6. Technical Architecture" in srs

    assert "No DevPlan was generated" in srs

    # Gaps and appendix should still be there with updated numbering

    assert "## 7. Known Gaps" in srs

    assert "## 8. Appendix" in srs

