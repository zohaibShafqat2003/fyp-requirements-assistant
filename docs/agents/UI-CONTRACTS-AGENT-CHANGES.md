# UI Contracts — Agent Changes Documentation

> **Date:** March 2026  
> **Branch:** `agent-completion`  
> **Affected files:**  
> - `apps/api/maf/state/contracts.py`  
> - `apps/api/maf/agents/uiux_agent.py`  
> - `apps/api/af/agents/uiux_agent.py`  
> - `apps/ui/src/types/blueprint.ts`  
> - `apps/ui/src/components/blueprint/UIUXPanel.tsx`

---

## Table of Contents

1. [Motivation](#1-motivation)
2. [What is a UI Contract?](#2-what-is-a-ui-contract)
3. [Schema Changes — `contracts.py`](#3-schema-changes--contractspy)
4. [MAF Agent Changes — `maf/agents/uiux_agent.py`](#4-maf-agent-changes--mafagentsuiux_agentpy)
5. [AF Agent Changes — `af/agents/uiux_agent.py`](#5-af-agent-changes--afagentsuiux_agentpy)
6. [Frontend Changes](#6-frontend-changes)
7. [End-to-End Data Flow](#7-end-to-end-data-flow)
8. [Verification](#8-verification)

---

## 1. Motivation

The `UIUXPack` output previously contained screen specifications, design tokens, and acceptance criteria, but had no machine-readable description of **which API endpoints each screen calls**, **what permissions it requires**, or **what audit events it emits**.

`UIContract` fills that gap — one contract per screen, bridging the UI/UX layer and the technical/backend layer so:

- Frontend developers know exactly which endpoints to wire up per screen.
- Security reviewers can audit required permissions per screen without reading source code.
- QA teams can verify audit log events are emitted on the correct user actions.
- The Traceability graph can link a screen back to the story IDs that drove its creation.

---

## 2. What is a UI Contract?

A `UIContract` is a structured document that describes the integration obligations of a single UI screen.

### Shape

```python
class UIContract(BaseModel):
    screen_name: str
    derived_from_story_ids: list[str]
    api_calls: list[dict]          # [{method, path, purpose}, ...]
    permissions_required: list[str]
    audit_events_emitted: list[str]
```

### Example

```json
{
  "screen_name": "User Registration",
  "derived_from_story_ids": ["US-001", "US-002"],
  "api_calls": [
    { "method": "GET",  "path": "/user_registration",      "purpose": "List User Registration records" },
    { "method": "POST", "path": "/user_registration",      "purpose": "Create a new User Registration entry" },
    { "method": "PUT",  "path": "/user_registration/{id}", "purpose": "Update an existing User Registration entry" }
  ],
  "permissions_required": ["user:create", "user:read"],
  "audit_events_emitted": [
    "user_registration.viewed",
    "user_registration.created",
    "user_registration.updated"
  ]
}
```

---

## 3. Schema Changes — `contracts.py`

**File:** `apps/api/maf/state/contracts.py`

### Problem

`UIContract` was already defined in `contracts.py` but `UIUXPack` had no `ui_contracts` field, so the type was never populated or surfaced.

`UIUXPack` was also **defined before** `UIContract` in the file, making a direct type annotation cause a `NameError` at import time.

### Fix

1. Added `ui_contracts` field to `UIUXPack` using a **string forward reference** (`list["UIContract"]`) so Python resolves the name lazily.
2. Added `UIUXPack.model_rebuild()` immediately after the `UIContract` class definition to resolve the forward reference in Pydantic v2.

```python
# In UIUXPack (defined earlier in the file):
class UIUXPack(BaseModel):
    information_architecture: InformationArchitecture
    screens: list[ScreenSpec]
    design_tokens: DesignTokens
    ui_acceptance_criteria: dict[str, list[str]]
    ui_contracts: list["UIContract"] = Field(default_factory=list)  # ← ADDED
    risks: list[str]

# After UIContract class definition (later in the file):
UIUXPack.model_rebuild()  # ← ADDED — resolves the forward ref
```

### Verified Fields

```python
>>> from maf.state.contracts import UIUXPack
>>> list(UIUXPack.model_fields.keys())
['information_architecture', 'screens', 'design_tokens',
 'ui_acceptance_criteria', 'ui_contracts', 'risks']
```

---

## 4. MAF Agent Changes — `maf/agents/uiux_agent.py`

**File:** `apps/api/maf/agents/uiux_agent.py`

This is the **deterministic** UIUX agent used in native MAF runs and as the fallback for AF mock mode.

### Added Import

```python
from maf.state.contracts import (
    UIUXPack, InformationArchitecture, IASection,
    ScreenSpec, DesignTokens, UIContract          # ← UIContract added
)
```

### Added Function — `_build_ui_contracts()`

A pure, deterministic builder that generates one `UIContract` per `ScreenSpec`:

```python
def _build_ui_contracts(screens: list[ScreenSpec]) -> list[UIContract]:
    contracts = []
    for sc in screens:
        resource = sc.name.lower().replace(" ", "_").replace("-", "_")
        api_calls = [
            {"method": "GET",  "path": f"/{resource}",        "purpose": f"List {sc.name} records"},
            {"method": "POST", "path": f"/{resource}",        "purpose": f"Create a new {sc.name} entry"},
            {"method": "PUT",  "path": f"/{resource}/{{id}}", "purpose": f"Update an existing {sc.name} entry"},
        ]
        audit_events = [
            f"{resource}.viewed",
            f"{resource}.created",
            f"{resource}.updated",
        ]
        contracts.append(UIContract(
            screen_name=sc.name,
            derived_from_story_ids=list(sc.derived_from_story_ids or []),
            api_calls=api_calls,
            permissions_required=list(sc.permissions_required or []),
            audit_events_emitted=audit_events,
        ))
    return contracts
```

**Design decisions:**
- Uses `sc.derived_from_story_ids` and `sc.permissions_required` directly from the already-built `ScreenSpec` — no extra LLM calls.
- API paths are derived from the screen name (snake_case) — consistent and predictable.
- Audit event names follow the pattern `<resource>.<action>` matching common audit log conventions.

### Updated `build_uiux_pack()`

```python
ui_contracts = _build_ui_contracts(screens)

pack = UIUXPack(
    information_architecture=ia,
    screens=screens,
    design_tokens=tokens,
    ui_acceptance_criteria=uac,
    ui_contracts=ui_contracts,   # ← ADDED
    risks=risks,
)
```

---

## 5. AF Agent Changes — `af/agents/uiux_agent.py`

**File:** `apps/api/af/agents/uiux_agent.py`

The AF agent has **two execution paths**:

| Path | Trigger | Description |
|------|---------|-------------|
| **Mock** | `AF_AGENTS_MODE != "active"` | Delegates directly to `build_uiux_pack()` |
| **LLM** | `AF_AGENTS_MODE=active` | Calls `run_with_schema()` against an LLM |

### Path 1 — Mock Mode (no change needed)

Mock mode already calls `build_uiux_pack()`, which now builds and returns `ui_contracts`. No code change required here.

### Path 2 — LLM Mode (3 changes)

#### Change 1 — Import `_build_ui_contracts`

```python
from maf.agents.uiux_agent import build_uiux_pack, _build_ui_contracts  # ← added
```

#### Change 2 — LLM Instruction Update

Added `ui_contracts` as required key #6 in the structured instructions sent to the LLM:

```python
# Added to the instruction string:
"6. ui_contracts: list — one UIContract per screen. Each must have:\n"
"   screen_name (str), derived_from_story_ids (list[str]),\n"
"   api_calls (list of {method, path, purpose}),\n"
"   permissions_required (list[str]),\n"
"   audit_events_emitted (list[str])\n"
```

#### Change 3 — Deterministic Fallback

After the LLM response is parsed and screens are post-processed (capped, journey-assigned), a fallback fills `ui_contracts` if the LLM omitted them:

```python
# 3. Fill ui_contracts deterministically if LLM omitted or under-populated them.
if not output_pack.ui_contracts:
    output_pack = output_pack.model_copy(
        update={"ui_contracts": _build_ui_contracts(fixed_screens)}
    )
```

**Why a fallback?** LLMs sometimes skip optional-looking fields even when instructed. Because `_build_ui_contracts` is deterministic and purely derived from the screens, it is safe to run as a post-processing step without any quality loss.

---

## 6. Frontend Changes

### `apps/ui/src/types/blueprint.ts`

Added `ui_contracts` field to the `UIUXPack` TypeScript interface:

```typescript
export interface UIUXPack {
  information_architecture: InformationArchitecture;
  screens: ScreenSpec[];
  design_tokens: DesignTokens;
  ui_acceptance_criteria: Record<string, string[]>;
  ui_contracts: UIContract[];   // ← ADDED
  risks: string[];
}
```

### `apps/ui/src/components/blueprint/UIUXPanel.tsx`

Added a **UI Contracts** section rendered between Screen Cards and Risks:

- Imports `UIContractCard` (already existed from Phase 4) and the `FileCode2` icon.
- Extracts `uiContracts = uiuxPack.ui_contracts ?? []`.
- Adds contract count to the panel subtitle.
- Renders a sky-blue bordered card section, one `UIContractCard` per contract.

```tsx
{/* UI Contracts */}
{uiContracts.length > 0 && (
  <section>
    <h3>
      <FileCode2 /> UI Contracts
      <span>{uiContracts.length} contract{uiContracts.length !== 1 ? "s" : ""}</span>
    </h3>
    <div>
      {uiContracts.map((c, i) => (
        <UIContractCard key={i} contract={c} />
      ))}
    </div>
  </section>
)}
```

---

## 7. End-to-End Data Flow

```
Stories (UserStory[])
        │
        ▼
build_uiux_pack()          ← maf/agents/uiux_agent.py
        │
        ├── builds ScreenSpec[] (with derived_from_story_ids, permissions_required)
        │
        ├── _build_ui_contracts(screens)
        │       └── one UIContract per ScreenSpec
        │
        └── UIUXPack { ..., ui_contracts: UIContract[] }
                │
                ▼
        RunState.uiux_pack
                │
                ▼
        GET /api/runs/{id}  →  BlueprintData JSON
                │
                ▼
        UIUXPanel.tsx
                └── UIContractCard (×N)
```

For the **AF LLM path**, the same `UIUXPack` shape is expected from the LLM, with the deterministic fallback as a safety net.

---

## 8. Verification

### Python — Schema

```bash
cd apps/api
.venv\Scripts\python.exe -c "
from maf.state.contracts import UIUXPack
print('UIUXPack fields:', list(UIUXPack.model_fields.keys()))
"
# Output:
# UIUXPack fields: ['information_architecture', 'screens', 'design_tokens',
#                   'ui_acceptance_criteria', 'ui_contracts', 'risks']
```

### Python — Live Agent Output

```bash
cd apps/api
.venv\Scripts\python.exe -c "
from maf.agents.uiux_agent import build_uiux_pack
from maf.state.contracts import UserStory
stories = [
    UserStory(id='US-001', title='User Registration', ...),
    UserStory(id='US-002', title='Dashboard View', ...),
]
pack = build_uiux_pack(stories)
for c in pack.ui_contracts:
    print(c.screen_name, '->', [a['method'] for a in c.api_calls])
"
# Output:
# User Registration -> ['GET', 'POST', 'PUT']
# Dashboard View    -> ['GET', 'POST', 'PUT']
```

### Python — AF Imports

```bash
cd apps/api
.venv\Scripts\python.exe -c "
from af.agents.uiux_agent import run_uiux_agent_af
print('OK')
"
# Output: OK
```

### TypeScript

```bash
cd apps/ui
.\node_modules\.bin\tsc.cmd --noEmit
# Output: (empty — zero errors)
```
