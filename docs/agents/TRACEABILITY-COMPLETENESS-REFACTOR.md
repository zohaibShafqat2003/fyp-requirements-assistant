# Traceability & Completeness Refactor Plan

**Source:** User-authored implementation guide reviewed against actual codebase.  
**Reviewed:** 2026-03-04  
**Status:** Approved with gap analysis — ready for phased implementation.

---

## Executive Summary

The guide's goal is correct and aligns with the existing architecture. The pipeline already has the
right overall shape (BA → UIUX → LeadDev → Validator → Composer). What is missing is explicit
machine-readable linkage between artifacts so the chain
`Story → Screen → UIContract → Endpoint → Task → Traceability Row` is provable end-to-end.

The table below summarises what already exists vs what is missing per phase.

---

## Current State vs. Guide — Gap Matrix

| Phase | Component | What exists today | What is missing |
|-------|-----------|-------------------|-----------------|
| 1 | `Story` model (`contracts.py`) | `id, journey, persona, title, story, objective, flow, ac, tags, linked_nfr_ids` | `StoryTraceHints` (screen_hints, api_hints, entity_hints), `entities`, `primary_action`, `business_value`, `preconditions`, `postconditions` |
| 1 | Native BA story builder | Deterministic per journey+role, INVEST ACs, audit/RBAC baked in | Does not populate `entities` or `trace_hints` |
| 1 | AF BA agent | Structured prompt, JSON schema | Does not require `screen_hints` / `api_hints` fields |
| 2 | `ScreenSpec` | `name, purpose, journey, derived_from_story_ids, ui_acceptance_criteria, states, permissions_required` | `screen_id` (stable hash), `derived_from_journeys`, `derived_from_personas`, `linked_entity_hints`, `priority` |
| 2 | `UIContract` | `screen_name, derived_from_story_ids, api_calls, permissions_required, audit_events_emitted` | `contract_id`, `screen_id` (ID-based join, not name-based) |
| 2 | `_build_ui_contracts()` | Builds one contract per screen, carries `derived_from_story_ids`, `permissions_required` ✅ | Does not stamp `contract_id` or `screen_id` on each contract |
| 3 | `ApiEndpoint` | `resource, method, path, purpose, authz, request_schema, response_schema` | `endpoint_id`, `derived_from_story_ids`, `derived_from_screen_ids`, `derived_from_contract_ids` |
| 3 | `DevTask` | `id, title, category, depends_on, story_ids` | `linked_screen_ids`, `linked_endpoint_ids`, `linked_contract_ids` |
| 3 | Native LeadDev agent | Derives `ui_contracts` from `uiux_pack.screens`, maps `derived_from_story_ids` and `permissions_required` ✅ | Does not mint a stable `endpoint_id`; does not carry `derived_from_screen_ids` / `derived_from_contract_ids` |
| 4 | `cross_checks.py` | `check_empty_story_mapping`, `check_over_broad_task_mapping`, `check_role_catalogue_consistency` | Orphan story/screen/contract/endpoint/task checks; `TraceabilityIssue`; `CrossArtifactReport`; coverage + audit consistency checks |
| 5 | `traceability.csv` | Columns: `story_id, title, persona, journey, nfr_tags, linked_nfr_ids, acceptance_criteria` | Cross-artifact columns: `screen_id, screen_name, contract_id, endpoint_id, method, path, task_id, task_title, permissions_required, audit_events, trace_status` |
| 5 | Additional artifacts | None | `traceability_summary.json`, `trace_graph.json` |

---

## Phase 1 — Story Completeness Refactor

### Approval status ✅ Approved

The core story fields are correct and solid. The guide's additions are additive and backward-safe.

### What to add

#### 1. `StoryTraceHints` sub-model

Add to `apps/api/maf/state/contracts.py`:

```python
class StoryTraceHints(BaseModel):
    """Hints for downstream agents — populated by BA, consumed by UIUX and LeadDev."""
    model_config = {"extra": "forbid"}

    screen_hints:   list[str] = Field(default_factory=list,
        description="Suggested screen names this story implies")
    api_hints:      list[str] = Field(default_factory=list,
        description="Suggested API resources this story implies (e.g. /patients, /appointments)")
    entity_hints:   list[str] = Field(default_factory=list,
        description="Domain entities involved (e.g. Patient, Appointment, LabResult)")
    nfr_hint_ids:   list[str] = Field(default_factory=list,
        description="NFR IDs the story author believes apply (may duplicate linked_nfr_ids)")
```

#### 2. Extend `Story` model

```python
# New optional fields — all have safe defaults so existing stories are not broken
primary_action:  str = Field("",              description="Core verb the user performs (e.g. submit, review, configure)")
business_value:  str = Field("",              description="Single-sentence business outcome")
preconditions:   list[str] = Field(default_factory=list, description="System/data state required before this story can execute")
postconditions:  list[str] = Field(default_factory=list, description="Guaranteed state after successful execution")
entities:        list[str] = Field(default_factory=list, description="Domain entities this story reads or writes")
trace_hints:     StoryTraceHints = Field(default_factory=StoryTraceHints)
```

#### 3. Native BA builder (`maf/agents/business_analyst.py`)

Populate the new fields deterministically in `_story_for_journey_role()`:

```python
# Derive entities from journey name (heuristic)
entity = journey.replace("_", " ").title().replace(" ", "")  # e.g. "LabManagement" → "LabRecord"
entities = [entity, "AuditLog", "User"]

# Derive screen/api hints from journey
screen_hint = f"{journey.replace('_', ' ').title()} Screen"
api_hint = f"/{journey.replace('_', '-')}"

return {
    ...existing fields...,
    "primary_action": verb,
    "business_value": f"Enables {role} to {verb} {journey.replace('_', ' ')} efficiently.",
    "entities": entities,
    "trace_hints": {
        "screen_hints": [screen_hint],
        "api_hints": [api_hint],
        "entity_hints": entities,
    },
}
```

#### 4. Schema guard (`maf/agents/_schema_guard.py`)

In `canonicalize_story_dict()`, ensure new fields default safely:

```python
# Ensure trace_hints exists as a dict with list sub-fields
if "trace_hints" not in out or not isinstance(out["trace_hints"], dict):
    out["trace_hints"] = {}
th = out["trace_hints"]
for k in ("screen_hints", "api_hints", "entity_hints", "nfr_hint_ids"):
    if not isinstance(th.get(k), list):
        th[k] = []

# Other new fields
for k in ("primary_action", "business_value"):
    if not isinstance(out.get(k), str):
        out[k] = ""
for k in ("preconditions", "postconditions", "entities"):
    if not isinstance(out.get(k), list):
        out[k] = []
```

#### 5. AF BA agent (`af/agents/business_analyst.py`)

Add to the structured prompt / JSON schema requirement:
```
"entities": ["<domain entity>"],
"trace_hints": {
  "screen_hints": ["<Screen Name>"],
  "api_hints": ["/resource-path"],
  "entity_hints": ["<Entity>"]
}
```

### Exit criteria

- All stories validate against expanded schema (no Pydantic errors).
- ≥ 90 % of native stories have non-empty `trace_hints.screen_hints`.
- No story missing `journey`, `persona`, `title`, or `ac`.

---

## Phase 2 — UIUX Traceability Refactor

### Approval status ✅ Approved

The existing UIUX agent already carries `derived_from_story_ids` and `permissions_required` —
this is the right foundation. The missing pieces are stable IDs.

### What to add

#### 1. Extend `ScreenSpec` (`contracts.py`)

```python
screen_id:               str = Field("",              description="Stable hash-based screen ID: scr_<10hex>")
derived_from_journeys:   list[str] = Field(default_factory=list)
derived_from_personas:   list[str] = Field(default_factory=list)
linked_entity_hints:     list[str] = Field(default_factory=list)
priority:                str = Field("medium",         description="high | medium | low")
```

#### 2. Extend `UIContract` (`contracts.py`)

```python
contract_id: str = Field("", description="Stable hash-based contract ID: ctr_<10hex>")
screen_id:   str = Field("", description="Matching screen_id from ScreenSpec")
```

#### 3. Deterministic ID generation helper

Add to `maf/agents/_schema_guard.py` or a new `maf/agents/_id_helpers.py`:

```python
def stable_screen_id(screen_name: str, journey: str, story_ids: list[str]) -> str:
    payload = {"name": screen_name, "journey": journey, "stories": sorted(story_ids)}
    return "scr_" + sha256_of_obj(payload)[:10]

def stable_contract_id(screen_id: str, story_ids: list[str]) -> str:
    payload = {"screen_id": screen_id, "stories": sorted(story_ids)}
    return "ctr_" + sha256_of_obj(payload)[:10]
```

#### 4. Update `_screens_from_stories()` (`maf/agents/uiux_agent.py`)

After building each `ScreenSpec`, add:

```python
screen_id = stable_screen_id(title, journey or "", [s.get("id","") for s in matching_stories])
# populate derived_from_journeys, derived_from_personas, linked_entity_hints from stories
```

#### 5. Update `_build_ui_contracts()` (`maf/agents/uiux_agent.py`)

```python
contract_id = stable_contract_id(sc.screen_id, sc.derived_from_story_ids)
contracts.append(UIContract(
    contract_id=contract_id,
    screen_id=sc.screen_id,
    screen_name=sc.name,
    ...existing fields...,
))
```

### Important note on ID stability

Per the guide: **use IDs + names, never names alone**. Screen names are user-facing strings that
may change. Joining on `screen_id` is always safe.

### Exit criteria

- Every `ScreenSpec` has a non-empty `screen_id`.
- Every `ScreenSpec` has ≥ 1 `derived_from_story_id`.
- Every `UIContract` has matching `contract_id` and `screen_id`.

---

## Phase 3 — LeadDev Must Derive from UI Contracts

### Approval status ✅ Approved with note

The native LeadDev agent **already** derives `ui_contracts` from `uiux_pack.screens` and maps
`derived_from_story_ids` into those contracts. This is the correct foundation.

What is missing is the stable `endpoint_id` on `ApiEndpoint` and the `screen_id`/`contract_id`
back-links on both endpoints and tasks.

### What to add

#### 1. Extend `ApiEndpoint` (`contracts.py`)

```python
endpoint_id:              str = Field("",              description="Stable hash ID: ep_<10hex>")
derived_from_story_ids:   list[str] = Field(default_factory=list)
derived_from_screen_ids:  list[str] = Field(default_factory=list)
derived_from_contract_ids:list[str] = Field(default_factory=list)
```

#### 2. Extend `DevTask` (`contracts.py`)

```python
linked_screen_ids:   list[str] = Field(default_factory=list)
linked_endpoint_ids: list[str] = Field(default_factory=list)
linked_contract_ids: list[str] = Field(default_factory=list)
```

#### 3. Stable endpoint ID helper

```python
def stable_endpoint_id(method: str, path: str) -> str:
    payload = {"method": method.upper(), "path": normalize_resource_name(path)}
    return "ep_" + sha256_of_obj(payload)[:10]
```

#### 4. `normalize_resource_name()` helper

Per the guide's recommendation to avoid path drift between UIUX and LeadDev:

```python
def normalize_resource_name(path: str) -> str:
    """Normalise /patient_registration and /patient-registration to the same key."""
    return path.lower().strip("/").replace("-", "_")
```

Use this consistently in both `_build_ui_contracts()` and the LeadDev endpoint builder.

#### 5. Update LeadDev endpoint builder (`maf/agents/leaddev_agent.py`)

When creating each `ApiEndpoint`:

```python
ApiEndpoint(
    resource=...,
    method=method,
    path=path,
    endpoint_id=stable_endpoint_id(method, path),
    derived_from_story_ids=list(sc_story_ids),
    derived_from_screen_ids=[sc.screen_id] if sc.screen_id else [],
    derived_from_contract_ids=[contract_id] if contract_id else [],
    ...existing fields...,
)
```

#### 6. Merge duplicate endpoints

When the same `(method, path)` appears across multiple contracts, merge links:

```python
# In endpoint deduplication pass:
existing.derived_from_story_ids  = sorted(set(existing.derived_from_story_ids  + new.derived_from_story_ids))
existing.derived_from_screen_ids = sorted(set(existing.derived_from_screen_ids + new.derived_from_screen_ids))
existing.derived_from_contract_ids = sorted(set(existing.derived_from_contract_ids + new.derived_from_contract_ids))
```

### Strict rules (from guide — enforced)

- No endpoint without ≥ 1 source contract.
- No task without ≥ 1 linked story or endpoint.
- Merging, not duplicating, when multiple screens reuse one endpoint.

### Exit criteria

- Every `ApiEndpoint` has a non-empty `endpoint_id`.
- Every `ApiEndpoint` has `derived_from_story_ids`.
- Every `DevTask` with category `UI` or `API` has `linked_story_ids`.

---

## Phase 4 — Validator Cross-Artifact Checks

### Approval status ✅ Approved

The existing `cross_checks.py` has 3 checks (empty story mapping, over-broad task mapping, role
catalogue). The guide adds orphan detection and a structured report type.

### Current checks (keep all, do not remove)

| Check | File | Status |
|-------|------|--------|
| `check_empty_story_mapping` | `validate/cross_checks.py` | ✅ Keep |
| `check_over_broad_task_mapping` | `validate/cross_checks.py` | ✅ Keep |
| `check_role_catalogue_consistency` | `validate/cross_checks.py` | ✅ Keep |

### New checks to add

#### 1. New Pydantic models (add to `validate/cross_checks.py` or new `validate/traceability_checks.py`)

```python
class TraceabilityIssue(BaseModel):
    type:     str   # orphan_story | orphan_screen | orphan_contract | orphan_endpoint | orphan_task | consistency
    severity: str   # info | low | medium | high
    id:       str   # the ID of the offending artifact
    message:  str

class CrossArtifactReport(BaseModel):
    orphan_stories:     list[TraceabilityIssue] = Field(default_factory=list)
    orphan_screens:     list[TraceabilityIssue] = Field(default_factory=list)
    orphan_contracts:   list[TraceabilityIssue] = Field(default_factory=list)
    orphan_endpoints:   list[TraceabilityIssue] = Field(default_factory=list)
    orphan_tasks:       list[TraceabilityIssue] = Field(default_factory=list)
    consistency_issues: list[TraceabilityIssue] = Field(default_factory=list)
```

#### 2. Orphan story check

A story is orphaned if it has no screen_hint, no matching screen `derived_from_story_ids`, and no
endpoint `derived_from_story_ids`.

```python
def check_orphan_stories(stories, uiux_pack, dev_plan) -> list[TraceabilityIssue]:
    all_linked_story_ids: set[str] = set()
    for sc in screens:
        all_linked_story_ids.update(sc.derived_from_story_ids)
    for ep in endpoints:
        all_linked_story_ids.update(ep.derived_from_story_ids)
    issues = []
    for s in stories:
        if s["id"] not in all_linked_story_ids:
            issues.append(TraceabilityIssue(
                type="orphan_story", severity="medium", id=s["id"],
                message=f"Story '{s['title']}' has no linked screen or endpoint."
            ))
    return issues
```

#### 3. Orphan screen check

```python
def check_orphan_screens(uiux_pack) -> list[TraceabilityIssue]:
    issues = []
    for sc in screens:
        if not sc.derived_from_story_ids:
            issues.append(TraceabilityIssue(
                type="orphan_screen", severity="medium", id=sc.screen_id or sc.name,
                message=f"Screen '{sc.name}' has no derived_from_story_ids."
            ))
    return issues
```

#### 4. Orphan contract check

```python
def check_orphan_contracts(uiux_pack) -> list[TraceabilityIssue]:
    issues = []
    for ctr in ui_contracts:
        if not ctr.derived_from_story_ids or not ctr.api_calls:
            issues.append(TraceabilityIssue(
                type="orphan_contract", severity="medium",
                id=ctr.contract_id or ctr.screen_name,
                message=f"Contract '{ctr.screen_name}' missing story links or api_calls."
            ))
    return issues
```

#### 5. Orphan endpoint check

```python
def check_orphan_endpoints(dev_plan) -> list[TraceabilityIssue]:
    issues = []
    for ep in endpoints:
        if not ep.derived_from_story_ids and not ep.derived_from_screen_ids:
            issues.append(TraceabilityIssue(
                type="orphan_endpoint", severity="medium", id=ep.endpoint_id or ep.path,
                message=f"Endpoint {ep.method} {ep.path} has no story or screen source."
            ))
    return issues
```

#### 6. Routing policy

Per the guide — apply in `maf/agents/validator.py`:

```python
# After running cross-artifact checks:
orphan_story_pct = len(orphan_story_ids) / max(1, len(stories))
if orphan_story_pct > 0.10:
    # Force global_summary to warn if >10% of stories are orphaned
    global_summary["status"] = _downgrade_status(global_summary["status"], "warn")

if any(i.severity == "high" for i in cross_artifact_report.orphan_stories):
    global_summary["status"] = "fail"
```

### Exit criteria

- Validator explicitly reports `cross_artifact_report` in quality output.
- A run cannot receive `pass` while > 10 % of stories are orphaned.
- Gap report carries traceability issue IDs.

---

## Phase 5 — Composer + Traceability Export

### Approval status ✅ Approved

The current `traceability.csv` only covers story-level data. It needs to be expanded to show the
full artifact chain.

### 1. Upgraded `traceability.csv`

File: `apps/api/composer/traceability.py` — replace `export_traceability_csv()`.

New columns:
```
story_id, story_title, journey, persona,
screen_id, screen_name,
contract_id,
endpoint_id, method, path,
task_id, task_title,
permissions_required, audit_events,
trace_status
```

**Row semantics:** One row per `(story, screen, endpoint)` join. If one story has 3 screens and
2 endpoints, it produces up to 6 rows deterministically. Partial chains get `trace_status=partial`.
Complete chains get `trace_status=complete`.

**Sort order:** `story_id ASC → screen_id ASC → endpoint_id ASC`.

**Never drop rows silently.** If a story has no screen, write the row with empty screen columns and
`trace_status=partial`.

### 2. `traceability_summary.json`

Add to `compose.py` after building the CSV:

```python
summary = {
    "stories_total":          len(stories),
    "stories_with_screens":   len({r.story_id for r in rows if r.screen_id}),
    "stories_with_endpoints": len({r.story_id for r in rows if r.endpoint_id}),
    "stories_with_tasks":     len({r.story_id for r in rows if r.task_id}),
    "orphan_story_ids":       sorted(orphan_story_ids),
    "orphan_screen_ids":      sorted(orphan_screen_ids),
    "orphan_endpoint_ids":    sorted(orphan_endpoint_ids),
}
artifacts_bytes["traceability_summary.json"] = (
    "traceability_summary_json", "application/json",
    _canonical_json_bytes(summary),
)
```

### 3. `trace_graph.json` (optional, for future UI)

```json
{
  "nodes": [
    {"id": "story_abc123", "type": "story", "label": "Patient Books Appointment"},
    {"id": "scr_def456",   "type": "screen"},
    {"id": "ctr_ghi789",   "type": "contract"},
    {"id": "ep_jkl012",    "type": "endpoint"},
    {"id": "tsk_mno345",   "type": "task"}
  ],
  "edges": [
    {"from": "story_abc123", "to": "scr_def456",  "type": "drives"},
    {"from": "scr_def456",   "to": "ctr_ghi789",  "type": "described_by"},
    {"from": "ctr_ghi789",   "to": "ep_jkl012",   "type": "calls"},
    {"from": "ep_jkl012",    "to": "tsk_mno345",  "type": "implemented_by"}
  ]
}
```

### Exit criteria

- `traceability.csv` shows full chains (story → screen → endpoint → task).
- Partial/orphan rows are visible.
- `traceability_summary.json` counts match CSV contents.

---

## Phase 6 — Tests + Safe Rollout

### Rollout order

Follow the guide's recommended rollout exactly:

1. **Contracts only first** — add all new fields with safe defaults. Run existing tests, confirm no breakage.
2. **Native MAF agents** — BA, UIUX, LeadDev, Validator, Compose. Keeps deterministic path correct first.
3. **AF agents** — BA prompt, UIUX prompt, LeadDev prompt, update deterministic fallbacks.
4. **Tests + golden brief** — run full pipeline, assert all IDs present.
5. **Frontend** — expose richer traceability data (already has UIContract panel; extend with counts).

### Tests to add

| Test | File | What it asserts |
|------|------|----------------|
| Story schema | `tests/test_story_schema.py` | Missing trace_hints → safe defaults, not crash |
| Story canonicalization | `tests/test_schema_guard.py` | New fields survive round-trip unchanged |
| Screen ID stable | `tests/test_uiux_agent.py` | Same screen → same screen_id across runs |
| UI contract builder | `tests/test_uiux_agent.py` | Each screen → 1 contract with contract_id and screen_id |
| Endpoint merge | `tests/test_leaddev_agent.py` | Duplicate (method, path) merges links, not duplicates |
| Endpoint trace | `tests/test_leaddev_agent.py` | Every endpoint has derived_from_story_ids |
| Orphan story | `tests/test_validator_cross_checks.py` | Unlinked story produces TraceabilityIssue |
| Orphan screen | `tests/test_validator_cross_checks.py` | Screen missing derived_from_story_ids produces issue |
| CSV row count | `tests/test_composer_trace_api.py` | Row count is stable across identical inputs |
| CSV partial rows | `tests/test_composer_trace_api.py` | Partial chains export with trace_status=partial |
| Summary counts | `tests/test_composer_trace_api.py` | Summary JSON counts match CSV |

### End-to-end golden brief assertion

```python
# In tests/phase10/ or similar golden-run test:
assert all(s.get("id")            for s in stories)
assert all(s.get("trace_hints")   for s in stories)
assert all(sc.get("screen_id")    for sc in screens)
assert all(ctr.get("contract_id") for ctr in contracts)
assert all(ep.get("endpoint_id")  for ep in endpoints)
assert "cross_artifact_report" in quality_report
assert traceability_csv_has_full_chain_rows
```

---

## File-by-File Change Summary

| File | Change | Priority |
|------|--------|----------|
| `maf/state/contracts.py` | Add `StoryTraceHints`; extend `Story`, `ScreenSpec`, `UIContract`, `ApiEndpoint`, `DevTask` | 🔴 P1 |
| `maf/agents/_schema_guard.py` | Add defaults for all new story fields in `canonicalize_story_dict()` | 🔴 P1 |
| `maf/agents/business_analyst.py` | Populate `entities`, `trace_hints`, `primary_action`, `business_value` in `_story_for_journey_role()` | 🔴 P1 |
| `maf/agents/uiux_agent.py` | Add `stable_screen_id()` call; stamp `screen_id`; update `_build_ui_contracts()` with `contract_id` and `screen_id` | 🔴 P1 |
| `maf/agents/leaddev_agent.py` | Add `stable_endpoint_id()`; stamp endpoints; add `derived_from_screen_ids`, `derived_from_contract_ids`; add `linked_screen_ids`, `linked_endpoint_ids` to tasks | 🔴 P1 |
| `validate/cross_checks.py` | Add `TraceabilityIssue`, `CrossArtifactReport`, orphan checks | 🟡 P2 |
| `maf/agents/validator.py` | Wire new cross-artifact checks; emit `cross_artifact_report`; apply routing policy | 🟡 P2 |
| `composer/traceability.py` | Replace `export_traceability_csv()` with full-chain version | 🟡 P2 |
| `maf/tools/compose.py` | Add `traceability_summary.json`; optionally add `trace_graph.json` | 🟡 P2 |
| `af/agents/business_analyst.py` | Add `entities`, `trace_hints` to prompt schema | 🟢 P3 |
| `af/agents/uiux_agent.py` | Require `screen_id`/`contract_id`; extend deterministic fallback | 🟢 P3 |
| `af/agents/leaddev_agent.py` | Add trace fields to prompt; update fallback | 🟢 P3 |

---

## Design Principles (from guide — preserved here for reference)

> **Do not let linkage remain implicit.**  
> Turn every important relationship into a field with an ID.

- IDs are join-safe. Names are user-facing. Always carry both.
- Deterministic IDs = reproducible runs = auditable output.
- Partial chains are exported, not hidden.
- The validator enforces completeness — a clean `pass` requires traceable artifacts.

---

## Postman Debugging Guide

Use the requests below to run and inspect a full pipeline run without the UI.
Set `{{base_url}}` (e.g. `http://localhost:8000`) and capture `run_id` from the `/maf/hello` response.

---

### 1 — Start a run (`POST /maf/hello`)

```
POST {{base_url}}/maf/hello
Content-Type: application/json

{
  "rich_brief": {
    "schema_version": "v2",
    "domain_config_version": "2026-03-04",
    "compiler_version": "v2",
    "title": "Healthsynch — Telehealth & Remote Patient Monitoring",
    "primary_objective": "To provide a comprehensive telehealth platform that enables secure remote patient monitoring, seamless video consultations, and real-time vital tracking to improve chronic care management and reduce hospital readmissions.",
    "domain": "healthcare",
    "region": "usa",
    "roles": [
      "Admin", "Auditor", "Care Coordinator", "Doctor",
      "IoT Device Technician", "Nurse", "Patient"
    ],
    "capabilities": [
      {
        "module_id": "appointments",
        "label": "Appointments",
        "selected_flows": ["book", "cancel", "reschedule", "send_reminder"],
        "custom_flows": [], "integrations": [], "edge_cases": "",
        "entities": ["Appointment", "Slot", "Provider", "Location"]
      },
      {
        "module_id": "billing",
        "label": "Billing & Claims",
        "selected_flows": ["generate_invoice", "process_payment"],
        "custom_flows": [],
        "integrations": ["insurance_gateway", "payment_provider"],
        "edge_cases": "",
        "entities": ["Invoice", "Claim", "InsurancePolicy", "Payment"]
      },
      {
        "module_id": "custom:remote_iot_device_management",
        "label": "Remote IoT Device Management",
        "selected_flows": [], "custom_flows": [], "integrations": [],
        "edge_cases": "", "entities": []
      },
      {
        "module_id": "ehr",
        "label": "EHR / Patient Records",
        "selected_flows": ["create_patient", "update_record", "view_record"],
        "custom_flows": ["sync_remote_device_data"],
        "integrations": ["hl7_fhir_gateway"],
        "edge_cases": "",
        "entities": ["Patient", "Encounter", "MedicalRecord", "Diagnosis", "Allergy"]
      },
      {
        "module_id": "telemedicine",
        "label": "Telemedicine",
        "selected_flows": ["join_session", "schedule_video", "send_message"],
        "custom_flows": ["generate_ai_session_summary", "record_patient_vitals_remotely"],
        "integrations": ["apple_healthkit", "google_fit", "secure_messaging", "twilio_video", "video_provider"],
        "edge_cases": "Must handle graceful degradation from video to audio-only automatically on low-bandwidth connections.",
        "entities": ["VideoSession", "ChatThread", "SharedDocument"]
      }
    ],
    "constraints": [
      "All critical operations must be audit-logged with tamper-evident, non-repudiable records.",
      "Health data must be handled with strict confidentiality, role-based access controls, and access logging.",
      "System must comply with applicable federal and state-level privacy regulations in the United States.",
      "System must enforce API rate limiting and brute-force protections on all endpoints.",
      "System must enforce role-based access control with least-privilege principles.",
      "System must have a tested Disaster Recovery plan with defined RPO and RTO.",
      "System must implement caching strategies to meet performance targets under peak load.",
      "System must implement real-time monitoring, alerting, and incident response procedures.",
      "System must integrate SMS/email notification services with delivery confirmation and opt-out support.",
      "System must integrate payment processing via a PCI-compliant gateway; card data must not be stored.",
      "System must integrate with external APIs via versioned, documented, and secure endpoints.",
      "System must maintain 24×7 availability with automated failover and defined recovery capabilities.",
      "System must meet strict regulatory compliance requirements with documented evidence of conformance.",
      "System must perform automated backups with verified restore testing on a regular schedule.",
      "System must require multi-factor authentication for all privileged accounts.",
      "System must respond within 200ms under normal load conditions.",
      "System must support at least 1500 concurrent users without performance degradation."
    ],
    "quality_flags": {
      "rbac": true, "mfa": true, "audit_logs": true, "rate_limits": true,
      "availability": "24x7", "backups": true, "dr": true, "monitoring": true,
      "caching": true, "compliance_level": "strict",
      "concurrent_users": 1500, "latency_ms": 200,
      "payment_provider": true, "sms_email": true, "external_api": true
    },
    "output_pack": "build",
    "depth": "detailed",
    "max_stories": 30,
    "success_metrics": [
      "95% patient onboarding completion rate",
      "99.9% uptime for core monitoring services",
      "Reduce hospital readmissions by 15%"
    ],
    "scope": "To provide a comprehensive telehealth platform that enables secure remote patient monitoring, seamless video consultations, and real-time vital tracking, enables Admin, Auditor, Care Coordinator, Doctor, IoT Device Technician, Nurse, and Patient to perform core workflows, with support for Telemedicine, EHR / Patient Records, Appointments, Billing & Claims, and Remote IoT Device Management.",
    "domain_hint": "healthcare"
  }
}
```

**Save `run_id` from the response body** — used in all requests below.

---

### 2 — Inspect agent state snapshot (`GET /maf/debug/state/{run_id}/{agent_name}`)

Returns the `RunState` fields that were active when the named agent ran.

```
GET {{base_url}}/maf/debug/state/{{run_id}}/DDA_Prepare
GET {{base_url}}/maf/debug/state/{{run_id}}/System_Analyze
GET {{base_url}}/maf/debug/state/{{run_id}}/Business_Analyze
GET {{base_url}}/maf/debug/state/{{run_id}}/UIUX_Design
GET {{base_url}}/maf/debug/state/{{run_id}}/LeadDev_Plan
GET {{base_url}}/maf/debug/state/{{run_id}}/Validate
```

**What to look for:**
- `DDA_Prepare` → confirm `domain_pack.ontology_ref = "hospital-v1"` and `agent_kit.agents` includes all 7 user roles (Admin, Auditor, Care Coordinator, Doctor, IoT Device Technician, Nurse, Patient).
- `Business_Analyze` → confirm `context_pack.key_personas` matches user roles, not just catalog defaults.
- `Validate` → confirm `quality_report.cross_artifact_report` is present.

---

### 3 — Inspect agent thread log (`GET /maf/threads/{run_id}/{agent_name}`)

Returns the message thread for one agent — useful for seeing exact inputs and prompt context.

```
GET {{base_url}}/maf/threads/{{run_id}}/DDA_Prepare
GET {{base_url}}/maf/threads/{{run_id}}/Business_Analyze
GET {{base_url}}/maf/threads/{{run_id}}/System_Analyze
GET {{base_url}}/maf/threads/{{run_id}}/Validate
```

**What to look for:**
- `inputs_summary` message → `personas` list should contain all user-selected roles.
- `prompt_context` message → `coverage_contract.journey_ids` should contain ≥ 6 journeys.

---

### 4 — List all agent threads for a run (`GET /maf/threads/{run_id}`)

Returns a summary of every thread in the run (all agents).

```
GET {{base_url}}/maf/threads/{{run_id}}
```

**What to look for:**
- All expected agents present: `DDA_Prepare`, `System_Analyze`, `Business_Analyze`, `UIUX_Design`, `LeadDev_Plan`, `Validate`.
- No agent missing from the list (indicates a pipeline crash before that step).

---

### 5 — List checkpoints (`GET /maf/checkpoints/{run_id}`)

Returns the list of persisted state checkpoints for the run.

```
GET {{base_url}}/maf/checkpoints/{{run_id}}
```

**What to look for:**
- One checkpoint per node (`NODE_A`, `NODE_B`, `DDA_Prepare`, `System_Analyze`, `Business_Analyze`, `UIUX_Design`, `LeadDev_Plan`, `Validate`).
- `state_sha256` present on each checkpoint — confirms state hash was stamped.
- If a checkpoint is missing, the pipeline crashed at that step; use `POST /maf/resume` with the `run_id` to retry from last checkpoint.

---

### Quick Postman environment variables

| Variable | Example value |
|----------|--------------|
| `base_url` | `http://localhost:8000` |
| `run_id` | _(paste from `/maf/hello` response)_ |

---

*This document was generated by reviewing the actual codebase against the user-authored guide.*  
*Update this file when implementing each phase to record what was done vs planned.*
