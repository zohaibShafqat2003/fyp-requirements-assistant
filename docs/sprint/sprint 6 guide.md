# ✅ Sprint 6 Implementation Guide — UIUX Agent Debug + Useful UI Specs

## Status: Complete (2026-04-29)

Sprint 6 is marked complete.

Sprint 6 goal: make `UIUX_Design` produce **real, useful, validated UI specifications**, while also showing clearly whether the selected output came from **native**, **AF/LLM**, or **fallback native**.

Your repo already has the correct base files:

📌 Native UIUX agent: `apps/api/maf/agents/uiux_agent.py` 
📌 AF/LLM UIUX wrapper: `apps/api/af/agents/uiux_agent.py` 
📌 UIUX contracts: `apps/api/maf/state/contracts.py` 
📌 AF dispatcher: `apps/api/af/runner.py` 
📌 Current UIUX guide: `docs/agents/UIUX-AGENT-GUIDE.md` 
📌 Sprint backlog says changes must stay deterministic, JSON-only, checkpointed, and debug-driven. 

---

# 0️⃣ Sprint 6 Scope

## 🎯 Sprint 6 objective

By the end of Sprint 6, UIUX should produce:

* ✅ actor-specific screen specs
* ✅ screen-to-story traceability
* ✅ useful domain components, not generic placeholders
* ✅ required UI states
* ✅ role visibility rules
* ✅ UI contracts for LeadDev
* ✅ debug traces showing native vs AF/LLM output
* ✅ validation gate before accepting AF output

## 🚫 Do not do in Sprint 6

Do **not** rewrite the whole `UIUXPack` schema unless tests prove it is required. Your current schema already has:

* `screens`
* `ui_contracts`
* `ui_acceptance_criteria`
* `states`
* `permissions_required`
* `derived_from_story_ids`
* `evidence_ids`
* `grounding_status`

So Sprint 6 should be a **controlled improvement**, not a full redesign.

---

# 1️⃣ Create Sprint Branch

```powershell
git checkout main
git pull origin main
git checkout -b sprint-6-uiux-agent-debug
```

Confirm you are on the branch:

```powershell
git branch
```

Expected:

```text
* sprint-6-uiux-agent-debug
```

---

# 2️⃣ Baseline Run Before Changes

## 2.1 Start backend

```powershell
cd apps/api
.venv\Scripts\activate
$env:USE_MAF="1"
$env:AF_ENABLED="1"
$env:AF_AGENTS_MODE="native"
$env:AF_MOCK_MODE="0"
$env:REPLAY_MODE="0"
$env:MAF_RAG_MODE="per_step"
$env:MAF_RAG_K="8"
$env:LLM_TEMPERATURE="0.0"
$env:ORCHESTRATOR_SEED="42"

python -m uvicorn main:app --reload --port 8000
```

## 2.2 Run your hospital benchmark in Postman

```http
POST http://localhost:8000/maf/hello
```

Use your rich hospital benchmark body.

## 2.3 Save baseline evidence

After the run completes, call:

```http
GET http://localhost:8000/maf/checkpoints/{run_id}
GET http://localhost:8000/maf/debug/state/{run_id}/UIUX_Design
GET http://localhost:8000/maf/debug/diff/{run_id}/UIUX_Design
GET http://localhost:8000/maf/debug/rag/{run_id}/UIUX_Design
GET http://localhost:8000/maf/threads/{run_id}/uiux
```

Create a note file:

```text
docs/debug/sprint6/SPRINT6_BASELINE.md
```

Add:

```markdown
# Sprint 6 Baseline

## Run
- run_id:
- mode: native
- date:

## Observed UIUX output
- screen_count:
- ui_contract_count:
- generic_component_screens:
- states_present:
- missing states:
- role problems:
- story mapping coverage:

## Main issues
- Native screens still use generic components.
- Missing validation_error / permission_denied states.
- No selected-source trace for native vs AF/LLM.
- No UIUX-specific validator gate.
```

---

# 3️⃣ Phase 1 — Add UIUX Validator

## 🎯 Goal

Create a validator that checks if a UIUX pack is actually usable.

It should catch:

* unknown story IDs
* unmapped stories
* invalid roles
* missing UI states
* generic components
* missing UI contracts

## 3.1 Create file

Create:

```text
apps/api/maf/agents/uiux_validator.py
```

Add:

```python
# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import Any


REQUIRED_UI_STATES = {
    "loading",
    "empty",
    "error",
    "success",
    "validation_error",
    "permission_denied",
}


GENERIC_COMPONENT_SET = {
    "Header",
    "Content",
    "Primary Action",
}


def _as_dict(pack: Any) -> dict[str, Any]:
    if pack is None:
        return {}
    if isinstance(pack, dict):
        return dict(pack)
    if hasattr(pack, "model_dump"):
        return pack.model_dump()
    return {}


def _screen_dict(screen: Any) -> dict[str, Any]:
    if isinstance(screen, dict):
        return dict(screen)
    if hasattr(screen, "model_dump"):
        return screen.model_dump()
    return {}


def validate_uiux_pack(
    *,
    pack: Any,
    stories: list[dict[str, Any]] | None,
    allowed_roles: list[str] | None,
) -> dict[str, Any]:
    """
    Validate UIUX output before accepting AF/LLM output.

    This validator is intentionally deterministic:
    - no LLM calls
    - no randomness
    - stable sorting
    - compact JSON-safe result
    """
    pack_d = _as_dict(pack)
    stories_l = list(stories or [])

    allowed = {
        str(role).strip()
        for role in list(allowed_roles or [])
        if str(role).strip()
    }

    story_ids = {
        str(story.get("id")).strip()
        for story in stories_l
        if str(story.get("id")).strip()
    }

    screens = [_screen_dict(screen) for screen in list(pack_d.get("screens") or [])]
    contracts = list(pack_d.get("ui_contracts") or [])

    mapped_story_ids: set[str] = set()
    problems: list[dict[str, Any]] = []

    for screen in screens:
        screen_name = str(
            screen.get("name") or screen.get("screen_id") or "unnamed_screen"
        ).strip()

        derived_ids = {
            str(item).strip()
            for item in list(screen.get("derived_from_story_ids") or [])
            if str(item).strip()
        }
        mapped_story_ids |= derived_ids

        unknown_story_ids = sorted(derived_ids - story_ids)
        if unknown_story_ids:
            problems.append({
                "type": "unknown_story_id",
                "screen": screen_name,
                "ids": unknown_story_ids,
            })

        roles = {
            str(item).strip()
            for item in list(screen.get("permissions_required") or [])
            if str(item).strip()
        }

        if allowed:
            invalid_roles = sorted(roles - allowed)
            if invalid_roles:
                problems.append({
                    "type": "invalid_permission_role",
                    "screen": screen_name,
                    "roles": invalid_roles,
                })

        states = set(dict(screen.get("states") or {}).keys())
        missing_states = sorted(REQUIRED_UI_STATES - states)
        if missing_states:
            problems.append({
                "type": "missing_ui_states",
                "screen": screen_name,
                "missing": missing_states,
            })

        components = {
            str(item).strip()
            for item in list(screen.get("components") or [])
            if str(item).strip()
        }

        if not components:
            problems.append({
                "type": "missing_components",
                "screen": screen_name,
            })
        elif components <= GENERIC_COMPONENT_SET:
            problems.append({
                "type": "generic_components",
                "screen": screen_name,
                "components": sorted(components),
            })

    unmapped_story_ids = sorted(story_ids - mapped_story_ids)

    mapping_coverage = round(
        len(story_ids & mapped_story_ids) / max(1, len(story_ids)),
        4,
    )

    screen_count = len(screens)
    contract_count = len(contracts)

    if screen_count == 0:
        problems.append({
            "type": "no_screens",
            "message": "UIUX pack contains no screens.",
        })

    if contract_count == 0:
        problems.append({
            "type": "no_ui_contracts",
            "message": "UIUX pack contains no UI contracts.",
        })

    return {
        "ok": not problems and mapping_coverage >= 0.90,
        "screen_count": screen_count,
        "contract_count": contract_count,
        "story_count": len(story_ids),
        "mapped_story_count": len(story_ids & mapped_story_ids),
        "mapping_coverage": mapping_coverage,
        "unmapped_story_ids": unmapped_story_ids,
        "problem_count": len(problems),
        "problems": problems[:50],
    }
```

## 3.2 Why this matters

This prevents AF/LLM output from being accepted just because it matches the schema. Schema-valid is not the same as useful.

---

# 4️⃣ Phase 2 — Add UIUX Summary Helper

## 🎯 Goal

Add a compact debug summary for native, AF, and selected UIUX outputs.

## 4.1 Edit file

Open:

```text
apps/api/maf/agents/uiux_agent.py
```

Add near helper functions:

```python
def summarize_uiux_pack(pack: Any) -> dict[str, Any]:
    """
    Compact deterministic summary for traces/debug.

    Used by runner to show:
    - native output summary
    - AF output summary
    - selected output summary
    """
    if pack is None:
        return {
            "present": False,
            "screen_count": 0,
            "contract_count": 0,
            "mapped_story_count": 0,
            "actors": [],
            "states_present": [],
            "generic_component_screen_count": 0,
        }

    if hasattr(pack, "model_dump"):
        pack_d = pack.model_dump()
    elif isinstance(pack, dict):
        pack_d = dict(pack)
    else:
        pack_d = {}

    screens = list(pack_d.get("screens") or [])
    contracts = list(pack_d.get("ui_contracts") or [])

    mapped_story_ids = sorted({
        str(story_id).strip()
        for screen in screens
        for story_id in list((screen or {}).get("derived_from_story_ids") or [])
        if str(story_id).strip()
    })

    actors = sorted({
        str(role).strip()
        for screen in screens
        for role in list((screen or {}).get("permissions_required") or [])
        if str(role).strip()
    })

    state_names = sorted({
        str(state_key).strip()
        for screen in screens
        for state_key in dict((screen or {}).get("states") or {}).keys()
        if str(state_key).strip()
    })

    generic_component_screens = []
    generic_set = {"Header", "Content", "Primary Action"}

    for screen in screens:
        components = {
            str(item).strip()
            for item in list((screen or {}).get("components") or [])
            if str(item).strip()
        }
        if components and components <= generic_set:
            generic_component_screens.append(
                str((screen or {}).get("screen_id") or (screen or {}).get("name") or "")
            )

    return {
        "present": True,
        "screen_count": len(screens),
        "contract_count": len(contracts),
        "mapped_story_count": len(mapped_story_ids),
        "mapped_story_ids_sample": mapped_story_ids[:10],
        "actors": actors,
        "states_present": state_names,
        "generic_component_screen_count": len(generic_component_screens),
        "generic_component_screens_sample": generic_component_screens[:5],
    }
```

## 4.2 Export helper

Open:

```text
apps/api/maf/agents/__init__.py
```

Change:

```python
from .uiux_agent import run_uiux_agent
```

to:

```python
from .uiux_agent import run_uiux_agent, summarize_uiux_pack
```

Add to `__all__`:

```python
"summarize_uiux_pack",
```

---

# 5️⃣ Phase 3 — Make Native UIUX Components Useful

## 🎯 Goal

Replace generic screen components with domain-specific components.

## 5.1 Open native UIUX file

```text
apps/api/maf/agents/uiux_agent.py
```

## 5.2 Add story-aware component builder

Add this helper:

```python
def _build_components_from_story(story: dict[str, Any]) -> list[str]:
    """
    Infer useful UI components from story text, journey, flow, and ACs.

    This stays deterministic and does not call any LLM.
    """
    text = " ".join([
        str(story.get("title") or ""),
        str(story.get("journey") or ""),
        str(story.get("objective") or ""),
        str(story.get("story") or ""),
        " ".join(str(x) for x in list(story.get("flow") or [])),
        " ".join(str(x) for x in list(story.get("ac") or [])),
    ]).lower()

    components: list[str] = ["Page Header"]

    if any(k in text for k in ["appointment", "schedule", "booking", "queue", "token"]):
        components += [
            "Appointment Calendar",
            "Availability Panel",
            "Queue Status Badge",
            "Reschedule Modal",
        ]

    if any(k in text for k in ["patient", "record", "profile", "history", "consent"]):
        components += [
            "Patient Lookup",
            "Record Summary Card",
            "History Timeline",
            "Consent Indicator",
        ]

    if any(k in text for k in ["doctor", "clinical", "diagnosis", "consultation"]):
        components += [
            "Clinical Notes Panel",
            "Diagnosis Field",
            "Treatment Plan Section",
            "Follow-up Recommendation Panel",
        ]

    if any(k in text for k in ["lab", "test", "result", "specimen", "critical"]):
        components += [
            "Lab Order Table",
            "Specimen Status Badge",
            "Result Upload Panel",
            "Critical Result Alert",
        ]

    if any(k in text for k in ["pharmacy", "prescription", "medicine", "dispense", "stock"]):
        components += [
            "Prescription Queue",
            "Medication Search",
            "Stock Availability Indicator",
            "Dispense Confirmation",
        ]

    if any(k in text for k in ["billing", "invoice", "payment", "claim", "finance"]):
        components += [
            "Invoice Line Items",
            "Payment Status Badge",
            "Discount or Insurance Panel",
            "Receipt Export Button",
        ]

    if any(k in text for k in ["admin", "role", "permission", "access", "rbac"]):
        components += [
            "Role Matrix",
            "Permission Toggle",
            "Audit Trail Viewer",
            "Confirmation Modal",
        ]

    if any(k in text for k in ["search", "lookup", "filter", "find", "list"]):
        components += [
            "Search Bar",
            "Filter Panel",
            "Data Table",
            "Pagination Controls",
        ]

    if any(k in text for k in ["create", "register", "submit", "update", "record", "generate"]):
        components += [
            "Form Fields",
            "Inline Validation Messages",
            "Submit Button",
            "Cancel Button",
        ]

    if any(k in text for k in ["report", "dashboard", "analytics", "summary"]):
        components += [
            "Metric Cards",
            "Chart Panel",
            "Export Button",
            "Date Range Filter",
        ]

    if len(components) == 1:
        components += [
            "Summary Card",
            "Action Panel",
            "Status Indicator",
        ]

    return _stable_unique(components)[:8]
```

## 5.3 Replace hardcoded components

Find this inside `_screens_from_stories()`:

```python
components=["Header", "Content", "Primary Action"],
```

Replace with:

```python
components=_build_components_from_story(s),
```

## ✅ Expected improvement

Before:

```json
"components": ["Header", "Content", "Primary Action"]
```

After:

```json
"components": [
  "Page Header",
  "Prescription Queue",
  "Medication Search",
  "Stock Availability Indicator",
  "Dispense Confirmation",
  "Form Fields",
  "Inline Validation Messages",
  "Submit Button"
]
```

---

# 6️⃣ Phase 4 — Add Required UI States

## 🎯 Goal

Every screen should explain what happens during:

* loading
* empty
* validation error
* permission denied
* error
* success

## 6.1 Find current states block

In:

```text
apps/api/maf/agents/uiux_agent.py
```

Current native states likely look like:

```python
states={
    "loading": "...",
    "empty": "...",
    "error": "...",
    "success": "...",
}
```

Replace with:

```python
states={
    "loading": f"Skeleton placeholder shown while {jn} data loads.",
    "empty": f"Informational message displayed when no {jn} records exist.",
    "validation_error": "Inline field errors are shown beside invalid or missing inputs before submission.",
    "permission_denied": f"Access is blocked unless the user has the {persona} role.",
    "error": "Error banner with description and retry action shown when the request fails.",
    "success": f"{jn.title()} action completed; confirmation toast with summary displayed.",
}
```

## ✅ Expected improvement

Before:

```json
"states": {
  "loading": "...",
  "empty": "...",
  "error": "...",
  "success": "..."
}
```

After:

```json
"states": {
  "loading": "...",
  "empty": "...",
  "validation_error": "...",
  "permission_denied": "...",
  "error": "...",
  "success": "..."
}
```

---

# 7️⃣ Phase 5 — Add Native UIUX Missing-Requirement Signals

## 🎯 Goal

UIUX should reveal gaps instead of hiding them.

Your current `UIUXPack` has `risks`, but not `missing_requirements`. So do this **without schema change** by adding missing UI signals into `risks`.

## 7.1 Add helper

In:

```text
apps/api/maf/agents/uiux_agent.py
```

Add:

```python
def _derive_uiux_risks(
    *,
    stories: list[dict[str, Any]],
    screens: list[ScreenSpec],
    allowed_roles: list[str],
) -> list[str]:
    risks: list[str] = [
        "Navigation may not cover all journeys; ensure IA includes missing flows.",
        "Accessibility requirements may be under-specified; add measurable ACs.",
    ]

    story_ids = {
        str(story.get("id")).strip()
        for story in stories
        if str(story.get("id")).strip()
    }

    mapped_story_ids = {
        str(story_id).strip()
        for screen in screens
        for story_id in list(screen.derived_from_story_ids or [])
        if str(story_id).strip()
    }

    unmapped = sorted(story_ids - mapped_story_ids)
    if unmapped:
        risks.append(
            "UIUX mapping gap: some stories are not mapped to screens: "
            + ", ".join(unmapped[:10])
        )

    roles_with_screens = {
        str(role).strip()
        for screen in screens
        for role in list(screen.permissions_required or [])
        if str(role).strip()
    }

    missing_roles = sorted(set(allowed_roles or []) - roles_with_screens)
    if missing_roles:
        risks.append(
            "UIUX actor coverage gap: no screen was generated for roles: "
            + ", ".join(missing_roles)
        )

    return sorted(_stable_unique(risks), key=lambda x: x.lower())
```

## 7.2 Use helper

In `build_uiux_pack()`, replace:

```python
risks = [
    "Navigation may not cover all journeys; ensure IA includes missing flows.",
    "Accessibility requirements may be under-specified; add measurable ACs.",
]
```

with:

```python
risks = _derive_uiux_risks(
    stories=stories,
    screens=screens,
    allowed_roles=_allowed_roles,
)
```

Then keep:

```python
risks=sorted(_stable_unique(risks), key=lambda x: x.lower()),
```

---

# 8️⃣ Phase 6 — Add UIUX Source Selection Debug in Runner

## 🎯 Goal

The runner must show:

```text
native produced?
AF/LLM produced?
selected output source?
fallback reason?
validation result?
```

The current architecture already has `AF_AGENTS_MODE=native|shadow|active` in `af/runner.py`.  Now Sprint 6 adds UIUX-specific source evidence.

## 8.1 Open runner

```text
apps/api/maf/runner.py
```

## 8.2 Add imports

Near existing imports:

```python
from maf.agents.uiux_agent import summarize_uiux_pack
from maf.agents.uiux_validator import validate_uiux_pack
```

If import conflict happens because `run_uiux_agent` is already imported through `maf.agents`, use:

```python
from maf.agents.uiux_agent import summarize_uiux_pack
from maf.agents.uiux_validator import validate_uiux_pack
```

## 8.3 Find UIUX block

Search in `runner.py`:

```text
UIUX_DESIGN
```

Find the block where native `run_uiux_agent(...)` is called and `state.uiux_pack` is assigned.

## 8.4 Implement source-selection pattern

Your block should follow this logic:

```python
elif step == UIUX_DESIGN:
    selected_stories = select_stories(list(state.stories or []), max_stories=UIUX_MAX_STORIES)

    await append_message(
        db,
        run_id,
        "uiux",
        "input",
        {
            "selected_story_count": len(selected_stories),
            "total_story_count": len(list(state.stories or [])),
            "journey_count": len({
                str(story.get("journey") or "")
                for story in selected_stories
                if str(story.get("journey") or "")
            }),
        },
    )

    native_pack = await run_uiux_agent(
        db=db,
        session_id=session_id,
        run_id=run_id,
        node_id=UIUX_DESIGN,
        stories=selected_stories,
        context_pack=state.context_pack,
        domain_pack=state.domain_pack,
        rag_hits=[hit.model_dump() for hit in state.rag_hits.hits] if state.rag_hits else [],
        rag_manifest_hash=state.pins.rag_manifest_hash,
    )

    af_result = None
    af_output = None
    af_validation = None

    selected_pack = native_pack
    selected_source = "native"
    fallback_reason = None

    af_mode = _af_agents_mode()

    if af_mode in {"shadow", "active"}:
        af_result = await _af_run_node(
            UIUX_DESIGN,
            db=db,
            state=state.model_copy(update={"stories": selected_stories}),
            brief=state.brief or {},
            run_id=run_id,
            session_id=session_id,
        )

        if af_result and af_result.get("ok"):
            af_output = af_result.get("output")
            await _af_shadow_compare(
                db,
                session_id,
                run_id,
                UIUX_DESIGN,
                native_pack,
                af_output,
            )

            af_validation = validate_uiux_pack(
                pack=af_output,
                stories=selected_stories,
                allowed_roles=list(state.rich_roles or []),
            )

            if af_mode == "active":
                if af_validation.get("ok"):
                    selected_pack = af_output
                    selected_source = "af"
                else:
                    selected_pack = native_pack
                    selected_source = "fallback_native"
                    fallback_reason = "af_uiux_validation_failed"
        else:
            if af_mode == "active":
                selected_pack = native_pack
                selected_source = "fallback_native"
                fallback_reason = "af_uiux_not_available"

    selected_validation = validate_uiux_pack(
        pack=selected_pack,
        stories=selected_stories,
        allowed_roles=list(state.rich_roles or []),
    )

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="uiux_agent",
        type="runner.uiux_output_selected",
        data={
            "node_id": UIUX_DESIGN,
            "af_mode": af_mode,
            "selected_source": selected_source,
            "fallback_reason": fallback_reason,
            "native_summary": summarize_uiux_pack(native_pack),
            "af_summary": summarize_uiux_pack(af_output) if af_output else None,
            "af_validation": af_validation,
            "selected_validation": selected_validation,
        },
        node_id=UIUX_DESIGN,
    )

    selected_screen_count = len(list((selected_pack or {}).get("screens") or []))
    if selected_screen_count > UIUX_SCREEN_HARD_LIMIT:
        raise RuntimeError(
            f"UIUX screen hard limit exceeded: {selected_screen_count} > {UIUX_SCREEN_HARD_LIMIT}"
        )

    selected_ui_ac_count = sum(
        len(list(screen.get("ui_acceptance_criteria") or []))
        for screen in list((selected_pack or {}).get("screens") or [])
    )
    if selected_ui_ac_count > UIUX_UI_AC_HARD_LIMIT:
        raise RuntimeError(
            f"UIUX AC hard limit exceeded: {selected_ui_ac_count} > {UIUX_UI_AC_HARD_LIMIT}"
        )

    state = state.model_copy(update={
        "uiux_pack": UIUXPack(**selected_pack),
    })
```

## ⚠️ Important note

Your actual `runner.py` may already have some of this logic. Do not duplicate the whole block blindly. Keep existing checkpoint/debug logic and insert:

* `native_pack`
* `af_output`
* `selected_source`
* `fallback_reason`
* `validate_uiux_pack(...)`
* `runner.uiux_output_selected` trace

---

# 9️⃣ Phase 7 — Strengthen AF/LLM UIUX Prompt

## 🎯 Goal

Make AF output match the same quality bar as native.

## 9.1 Open

```text
apps/api/af/agents/uiux_agent.py
```

## 9.2 Find `instructions = (...)`

Add these rules inside the prompt:

```python
"## SPRINT 6 UIUX QUALITY RULES\n"
"Every screen.states MUST include all keys: loading, empty, error, success, validation_error, permission_denied.\n"
"Components must be domain-specific and screen-specific. Do NOT return only generic components like Header, Content, Primary Action.\n"
"Every derived_from_story_ids value MUST come from the provided stories list.\n"
"Every permissions_required value MUST come from the allowed role list only.\n"
"If a story cannot be represented safely as UI, include the risk in risks instead of inventing unsupported screens.\n"
"Every screen must make clear who can view, create, edit, approve, or retry the action through permissions_required and ui_acceptance_criteria.\n\n"
```

## 9.3 Update existing state rule

Find where it currently says:

```text
states object with keys: loading, empty, error, success
```

Change it to:

```text
states object with keys: loading, empty, error, success, validation_error, permission_denied
```

---

# 🔟 Phase 8 — Add Post-processing Guard in AF Wrapper

## 🎯 Goal

Even if LLM misses new states, wrapper should repair missing states deterministically before runner validation.

## 10.1 Add helper in AF UIUX file

In:

```text
apps/api/af/agents/uiux_agent.py
```

Add:

```python
def _ensure_required_screen_states(screen: ScreenSpec) -> ScreenSpec:
    states = dict(screen.states or {})

    defaults = {
        "loading": "Skeleton placeholder shown while screen data loads.",
        "empty": "Empty state explains that no matching records are available.",
        "error": "Error banner explains the failure and provides a retry action.",
        "success": "Success confirmation is shown after the action completes.",
        "validation_error": "Inline validation errors are shown before submission.",
        "permission_denied": "Access denied message is shown when the role lacks permission.",
    }

    for key, value in defaults.items():
        states.setdefault(key, value)

    return screen.model_copy(update={"states": states})
```

## 10.2 Use it after fixed screens

Find:

```python
fixed_screens.append(sc)
```

After journey assignment, before `output_pack = output_pack.model_copy(...)`, add:

```python
fixed_screens = [_ensure_required_screen_states(sc) for sc in fixed_screens]
```

Also apply after permission canonicalization if needed:

```python
fixed_screens_2.append(
    _ensure_required_screen_states(sc.model_copy(update={"permissions_required": _clean}))
)
```

---

# 1️⃣1️⃣ Phase 9 — Add Tests

Create folder:

```text
apps/api/tests/sprint6/
```

---

## 11.1 Test validator rejects unknown story IDs

Create:

```text
apps/api/tests/sprint6/test_uiux_validator.py
```

Add the test case shown in the plan (validator rejects unknown story ids).

---

## 11.2 Test validator rejects invalid roles

Add the test case shown in the plan (invalid roles).

---

## 11.3 Test validator catches missing states

Add the test case shown in the plan (missing validation/permission states).

---

## 11.4 Test native components are not generic

Create:

```text
apps/api/tests/sprint6/test_uiux_native_components.py
```

Add the test case shown in the plan (native components inference).

---

## 11.5 Test native states include Sprint 6 required states

Add the test case shown in the plan (native UIUX has required states).

---

# 1️⃣2️⃣ Phase 10 — Run Tests

From:

```powershell
cd apps/api
```

Run Sprint 6 tests:

```powershell
python -m pytest apps/api/tests/sprint6 -q
```

If path is already `apps/api`, use:

```powershell
python -m pytest tests/sprint6 -q
```

Then run related existing tests:

```powershell
python -m pytest tests/debug/test_maf_debug_read_apis.py -q
python -m pytest tests/phase10/test_af_agents_use_run_with_schema.py -q
```

Run broader sanity:

```powershell
python -m pytest tests -q
```

---

# 1️⃣3️⃣ Phase 11 — Manual Mode Verification

## 13.1 Native mode

```powershell
$env:AF_AGENTS_MODE="native"
python -m uvicorn main:app --reload --port 8000
```

Run:

```http
POST http://localhost:8000/maf/hello
```

Check:

```http
GET http://localhost:8000/maf/debug/state/{run_id}/UIUX_Design
```

Expected:

```text
uiux_pack exists
screens exist
components are domain-specific
states include validation_error and permission_denied
ui_contracts exist
```

Trace should show:

```json
{
  "type": "runner.uiux_output_selected",
  "selected_source": "native",
  "fallback_reason": null
}
```

---

## 13.2 Shadow mode

```powershell
$env:AF_AGENTS_MODE="shadow"
```

Run same benchmark.

Expected:

```json
{
  "selected_source": "native",
  "af_summary": {
    "present": true
  }
}
```

Important:

```text
Shadow mode must not replace native output.
```

---

## 13.3 Active mode

```powershell
$env:AF_AGENTS_MODE="active"
```

Run same benchmark.

Expected if AF output passes:

```json
{
  "selected_source": "af",
  "fallback_reason": null
}
```

Expected if AF output fails validator:

```json
{
  "selected_source": "fallback_native",
  "fallback_reason": "af_uiux_validation_failed"
}
```

Both are acceptable as long as the reason is visible.

---

# 1️⃣4️⃣ Phase 12 — Update UIUX Documentation

Open:

```text
docs/agents/UIUX-AGENT-GUIDE.md
```

Add a new section describing Sprint 6 changes and the `runner.uiux_output_selected` trace structure.

---

# 1️⃣5️⃣ Phase 13 — Create Sprint 6 Result File

Create:

```text
docs/debug/sprint6/SPRINT6_FIXED_RESULT.md
```

Add the result template and evidence fields described in the plan.

---

# ✅ Sprint 6 Acceptance Matrix

| Check              | Pass condition                                                                                   |
| ------------------ | ------------------------------------------------------------------------------------------------ |
| Native components  | No screen only uses `Header`, `Content`, `Primary Action`                                        |
| Required states    | Every screen has `loading`, `empty`, `error`, `success`, `validation_error`, `permission_denied` |
| Story traceability | `mapping_coverage >= 0.90`                                                                       |
| Role governance    | No non-canonical role in `permissions_required`                                                  |
| UI contracts       | `ui_contracts` exists and links to screens                                                       |
| AF debug           | Trace includes `af_summary`                                                                      |
| Source debug       | Trace includes `selected_source`                                                                 |
| Active fallback    | Bad AF output falls back to native                                                               |
| Shadow safety      | Shadow mode never replaces native                                                                |
| Determinism        | Same benchmark gives stable screen count and selected source                                     |

---

# 🧪 Final Verification Commands

```powershell
cd apps/api

python -m pytest tests/sprint6 -q
python -m pytest tests/debug/test_maf_debug_read_apis.py -q
python -m pytest tests/phase10/test_af_agents_use_run_with_schema.py -q
python -m pytest tests -q
```

Then commit:

```powershell
git status
git add apps/api/maf/agents/uiux_agent.py
git add apps/api/maf/agents/uiux_validator.py
git add apps/api/maf/agents/__init__.py
git add apps/api/af/agents/uiux_agent.py
git add apps/api/maf/runner.py
git add apps/api/tests/sprint6
git add docs/agents/UIUX-AGENT-GUIDE.md
git add docs/debug/sprint6

git commit -m "Sprint 6: strengthen UIUX agent validation and debug source selection"
git push origin sprint-6-uiux-agent-debug
```

---

# ✅ Recommended implementation order

📌 Follow this exact order:

1. Baseline current UIUX output.
2. Add `uiux_validator.py`.
3. Add `summarize_uiux_pack()`.
4. Replace generic native components.
5. Add required UI states.
6. Add runner source-selection trace.
7. Strengthen AF prompt.
8. Add AF state repair helper.
9. Add Sprint 6 tests.
10. Run native → shadow → active verification.
11. Update docs.
12. Commit branch.

This keeps Sprint 6 focused, measurable, and safe for your main pipeline.
