# UI Implementation Guide

> **Status:** ✅ Implemented — All phases complete  
> **Location:** `docs/ui/UI_Implementation_Guide.md`  
> **Last Updated:** 2026-04-14

---

## Table of Contents

1. [UI-Only Rules (read first)](#ui-only-rules-read-first)
2. [Phase UI-1 — Build Wizard (no backend)](#phase-ui-1--build-wizard-no-backend)
3. [Phase UI-2 — Wire to Backend](#phase-ui-2--wire-to-backend)
4. [Phase UI-3 — Polish](#phase-ui-3--polish)
5. [MAF/AF Alignment Fixes (pre-requisite)](#mafaf-alignment-fixes-pre-requisite)
6. [Data Contracts](#data-contracts)
7. [Deliverables Checklist](#deliverables-checklist)

---

## Reality Sync (2026-04-14)

This guide contains historical V1 examples. The current codebase uses V2 as primary.

- Current submit contract: `POST /maf/hello` with `{ "rich_brief": RichBrief }`
- Legacy fallback still supported: `{ "brief": Brief }`
- Compiler source of truth: `apps/ui/src/lib/intake/compilerV2.ts` (`compileRichBrief`)
- API client source of truth: `packages/client/src/api.ts` (`startMafRun`)
- Pipeline console tabs now: `Live Stream`, `Live State`, `Checkpoint JSON`, `Metadata`
- `Prompt Hash` tab is removed from current runtime UI

---

## UI-Only Rules (read first)

These rules govern all UI work. **No exceptions.**

### Rule 1 — Backend must remain untouched 🔒

UI work must **not** require any of:
- New endpoints
- New request/response fields
- Database changes
- API schema changes

UI adapts to the existing MAF entrypoint as-is.

### Rule 2 — Only touch safe UI files 🔒

| ✅ Allowed | 🚫 Do NOT touch |
|-----------|----------------|
| `apps/ui/src/app/page.tsx` | `apps/api/**` |
| `apps/ui/src/components/**` | `prompts/` folder |
| `apps/ui/src/lib/**` | Backend validators / quality logic |
| `apps/ui/src/styles/**` | DB / checkpoints / storage code |
| `packages/client/src/api.ts` | — |

### Rule 3 — Form is UI-structured, submission stays `RichBrief` (V2) 🔒

The wizard collects rich info, but the final payload sent to backend **must always be:**

```json
{
  "rich_brief": {
    "schema_version": "v2",
    "title": "...",
    "primary_objective": "...",
    "scope": "...",
    "domain": "healthcare|finance|ecommerce|...",
    "roles": ["..."],
    "capabilities": [],
    "constraints": ["..."],
    "quality_flags": {},
    "output_pack": "...",
    "depth": "...",
    "max_stories": 30,
    "success_metrics": []
  }
}
```

The wizard is purely a UX upgrade. Backend still supports legacy brief shape for compatibility.

### Rule 4 — Structured fields compile deterministically into `scope` + `constraints` 🔒

**Scope** = a deterministic sentence built from selected capability blocks:
> `"System supports identity & access, record management, transactions, reporting, and integrations."`

**Constraints** = deterministic list from region + operations + compliance + custom needs:

| Input | Compiled constraint |
|-------|-------------------|
| `region: uk_eu` | `"Comply with GDPR-style data protection requirements."` |
| `availability: 24x7` | `"System must support 24×7 availability with incident handling."` |
| `data: transaction_data` | `"Transaction data must be integrity-protected and auditable."` |
| `risk_tolerance: low` | `"Acceptance criteria must be strict with minimal assumptions."` |

Rules: **sort alphabetically · dedupe · stable phrases only**

### Rule 5 — Domain-neutral UI only 🔒

Show abstract concepts first, optional domain examples as hints:

| ✅ Use (abstract) | 💡 Example hint only |
|------------------|---------------------|
| End User / Operator / Admin | Finance: Teller · Healthcare: Doctor · E-commerce: Seller |
| Record Management / Transactions | Finance: Ledger · Healthcare: Patient records |

Structure is **identical** across domains — only suggestions differ.

### Rule 6 — Freedom section must compile into constraints 🔒

Custom Needs (textarea + chips) must be converted to `constraints[]` using:
1. **User-selected chips** (preferred — fully deterministic)
2. **Simple keyword matching** (UI-side only, no backend involvement)

🚫 Raw paragraphs must **not** be the only input sent to backend.

### Rule 7 — Impact Preview panel is UI-only 🔒

The right panel (coverage meter, warnings, impact flags) must be:
- ✅ Purely computed in frontend JavaScript
- 🚫 Not dependent on any backend call or new API support

### Rule 8 — Minimal integration change: replace entry call only 🔒

Replace the current two-call flow with a single MAF call:

```ts
// ❌ OLD:
const session = await createSession(brief);
await startRun(session.session_id, brief);

// ✅ NEW:
const { run_id } = await startMafRun(brief);  // POST /maf/hello
router.push(`/run/${run_id}`);
```

> ⚠️ **Root bug (fixed):** `POST /maf/hello` returns **both** `run_id` and `session_id`. Original code navigated to `/run/${session_id}`, but `GET /runs/{id}` does `db.get(RunDB, id)` — a **primary-key lookup on `RunDB.id = run_id`**. `session_id` is a _different_ UUID stored in a separate sessions table, so every backend call returned `RUN_NOT_FOUND`. Always route to `/run/${run_id}`.

This is the **only** backend-touching change.

### Rule 9 — Don't break the existing run page 🔒

`/run/{run_id}` must work end-to-end:
- `GET /runs/{run_id}` → primary-key lookup ✅ (use `run_id`, **not** `session_id`)
- SSE trace (`GET /trace/{session_id}/stream`) still uses `session_id` — retrieved from the run record after navigation ✅
- `GET /download/{session_id}/info` still uses `session_id` — same as above ✅
- Quality/Gaps UI fixes are **separate** from the form upgrade

### Rule 10 — Safe defaults always 🔒

| Setting | Default |
|---------|---------|
| Domain | Auto-detect (or explicit — only 3 options) |
| Risk tolerance | Medium |
| Assumption policy | Ask when unclear |

These defaults reduce hallucination and improve output reliability.

---

## ⚡ Prerequisite Gate — Fix the Connection First

> [!IMPORTANT]
> **Do not start building the wizard until these four fixes are complete and you can successfully trigger a pipeline run from the existing UI.** The new form is useless if the submit button is broken.

### Fix 1 — `packages/client/src/api.ts`
Delete `createSession` and `startRun`. Add:
```ts
export async function startMafRun(richBrief: RichBrief) {
  const resp = await request<OkEnvelope<{ run_id: string; session_id: string }>>(
    "/maf/hello",
    { method: "POST", body: JSON.stringify({ rich_brief: richBrief }) }
  );
  return resp.data;
}
```

### Fix 2 — `apps/ui/src/app/page.tsx`
Replace the two-step submission with a single `startMafRun` call. Route using the returned **`run_id`** (not `session_id` — see Rule 8 warning above):
```ts
// OLD:
const session = await createSession(brief);
await startRun(session.session_id, brief);
router.push(`/run/${session.session_id}`);

// NEW:
const { run_id } = await startMafRun(richBrief);  // ← run_id, not session_id
router.push(`/run/${run_id}`);
```

### Fix 3 — `apps/ui/src/types/quality.ts`
Update `GlobalQualitySummary` to match MAF fields:
```ts
export interface GlobalQualitySummary {
  avg_invest: number;
  avg_iso: number;
  status: "pass" | "warn" | "fail";
  thresholds_met: boolean;
}
```

### Fix 4 — `apps/ui/src/types/gaps.ts` + `apps/ui/src/components/GapPanel.tsx` ✅

> **Note:** The original spec assumed a flat `GapReport` shape, but the actual MAF backend returns a nested structure. The implementation was aligned to the **real backend model** — not the spec's proposed shape.

**Actual `gaps.ts` shape (matches real backend `GapReport`):**

| Field | Type | Note |
|---|---|---|
| `report.coverage` | `CoverageResult` | Has `.summary` (flat arrays) + `.gaps` |
| `report.coverage.summary` | `CoverageSummary` | `journeys_covered[]`, `journeys_missing[]`, `roles_covered[]`, etc. |
| `report.coverage.gaps` | `GapItem[]` | `g.type`, `g.severity`, `g.message` |
| `report.dedupe` | `DedupeResult` | Has `.merges[]` + `.clusters[]` |
| `report.dedupe.merges` | `DuplicatePair[]` | `m.score` (not `m.similarity`) |

`GapPanel.tsx` uses `report.coverage?.summary`, `report.dedupe?.merges`, `g.type`, `m.score` — all correct for real backend.

### Gate check ✅ — All complete
- [x] `POST /maf/hello` called on submit via `startMafRun()` in `packages/client/src/api.ts`
- [x] Browser navigates to `/run/{run_id}` (the PK — **not** session_id)
- [x] `GET /runs/{run_id}` returns 200 (confirms correct ID in URL)
- [x] Live trace events appear on the run page
- [x] Quality tab: `GlobalQualitySummary` updated to MAF fields (`avg_invest`, `avg_iso`, `status`, `thresholds_met`)
- [x] Gaps tab: `GapPanel.tsx` + `gaps.ts` aligned to real backend `GapReport` shape

---

## Phase UI-1 — Build Wizard (no backend)

> **Goal:** Full stepper UI works and shows compiled `RichBrief` JSON in review step — no backend calls yet.

### Files to create

```
apps/ui/src/
  components/intake/
    RequirementsIntakeWizard.tsx    ← root wizard + stepper shell
    ImpactPreviewPanel.tsx          ← right panel (coverage + warnings + impacts)
    CoverageMeter.tsx               ← progress ring component
    steps/
      StepProjectContext.tsx        ← Step 1
      StepActors.tsx                ← Step 2
      StepCapabilities.tsx          ← Step 3
      StepOperations.tsx            ← Step 4
      StepDataCompliance.tsx        ← Step 5
      StepQualityRisk.tsx           ← Step 6
      StepCustomNeeds.tsx           ← Step 7
      StepReviewSubmit.tsx          ← Step 8 (shows compiled JSON)
  lib/
    contracts/
      requirementsIntake.schema.ts  ← Zod schema + TS types
    intake/
      compiler.ts                   ← compileScope() + compileConstraints()
      coverageScore.ts              ← coverage formula
      impactRules.ts                ← deterministic impact preview rules
    suggestions/
      healthcare.ts
      finance.ts
      ecommerce.ts
```

### Steps breakdown

Following `RequirementsIntakeV1`, here is what each step collects:

| Step | What it collects | Key UX detail |
|------|-----------------|---------------|
| 1 Context | project name, domain, region, org type, scale | domain = suggestions only, not schema |
| 2 Actors | primary users, operator roles, custom roles (tag input) | `TagInput` component |
| 3 Capabilities | functional modules via expandable checkbox tiles | accordion per module |
| 4 Operations | availability, users, offline, languages | `24x7` hint shows HA warning in preview |
| 5 Data & Compliance | data classes (pills), audit, retention | pills not checkboxes (reduces bias) |
| 6 Quality & Risk | top 3 attributes max enforced, delivery pref | `MultiSelectChips` with max=3 |
| 7 Custom Needs | free text + chips → structured intents | keyword match stays UI-side |
| 8 Review & Submit | shows compiled `RichBrief` JSON + copy button | no backend call yet |

### Acceptance criteria ✅ — All complete

- [x] All 8 steps render with correct fields (`StepProjectContext`, `StepActors`, `StepCapabilities`, `StepOperations`, `StepDataCompliance`, `StepQualityRisk`, `StepCustomNeeds`, `StepReviewSubmit`)
- [x] Impact Preview panel (`ImpactPreviewPanel.tsx`) updates live as user fills fields
- [x] Coverage score — **deductive model** (`coverageScore.ts`): starts at 100, deducts per missing field; includes cross-field inconsistency deductions. (Spec said additive — actual is smarter.)
- [x] Review step shows compiled `BriefInput` JSON with copy button
- [x] Per-step status via `computeStepStatuses()` in `stepValidator.ts` (done/warn/empty badges)
- [x] No backend calls during wizard editing — only on final submit

---

## Phase UI-2 — Wire Submit to Backend

> **Goal:** Connect the wizard's Generate button to `POST /maf/hello` and navigate to `/run/{run_id}`. This reuses the same Prerequisite Gate fixes — just now wired up through the new wizard instead of the old form.
> 
> ⚠️ Use `run_id` from the response — **not** `session_id`. See Rule 8.

### Files to modify

#### `packages/client/src/api.ts`
- **Remove** `createSession`, `startRun`
- **Add:**
```ts
export async function startMafRun(richBrief: RichBrief) {
  const resp = await request<OkEnvelope<{ run_id: string; session_id: string }>>(
    "/maf/hello",
    { method: "POST", body: JSON.stringify({ rich_brief: richBrief }) }
  );
  return resp.data;
}
```
- Keep `getSession`, `getBundleLinks` as-is

#### `apps/ui/src/app/page.tsx`
- Replace the existing brief form with `<RequirementsIntakeWizard />`
- Wizard's `onSubmit` calls `startMafRun(compiledBrief)` and navigates to `/run/{run_id}`

#### `apps/ui/src/components/intake/StepReviewSubmit.tsx`
- Wire `Generate` button to `startMafRun`
- Show spinner while pending
- On success: `router.push(/run/${run_id})`  ← `run_id` is the RunDB PK
- On error: show error message with `run_id` if available (crash recovery hint)

### Compiler functions (`lib/intake/compiler.ts`) ✅ Implemented

Current V2 path uses `lib/intake/compilerV2.ts` and `compileRichBrief(intake)`.

> **Note:** All compiler functions take the full `RequirementsIntake` object — not split arguments. Constraints are **conditionally gated** (nothing fires unless explicitly triggered), sorted alphabetically, and deduped via `Set`.

```ts
// Scope sentence from actual actor + capability selections (not a template)
export function compileScope(intake: RequirementsIntake): string

// Conditionally-gated, sorted + deduped constraints array
export function compileConstraints(intake: RequirementsIntake): string[]

// Final BriefInput ready for /maf/hello
export function compileBriefInput(intake: RequirementsIntake): {
  title: string; scope: string; constraints: string[]; domain_hint?: string;
}
```

### Constraint gates (actual implementation — conditional, not a template map)

The spec showed a simple `CONSTRAINT_TEMPLATES` lookup. The actual implementation is more powerful: each constraint fires **only** when its gate condition is true.

| Gate condition | Constraint generated |
|---|---|
| `region = uk_eu` | UK/EU data protection compliance |
| `region = usa` | US federal/state privacy regulations |
| `data_classes` includes `pii` | PII encryption + access controls |
| `data_classes` includes `transaction_data` | Integrity-protected, auditable, tamper-evident records |
| `data_classes` includes `health_data` | Strict confidentiality + RBAC + access logging |
| `audit_logging = true` | Tamper-evident audit logs |
| `regulatory_awareness = strict` | Documented regulatory conformance |
| `retention_years > 0` | Dynamic: `"Data must be retained for N year(s)..."` |
| `offline_mode = true` | Offline + secure sync-on-reconnect |
| `multi_region = true` | Multi-region + data residency controls |
| `languages.length > 1` | Multi-language + locale formatting |
| `availability = 24x7` | 24×7 availability + automated failover |
| `quality = performance` + `peak_users > 0` | Dynamic: `"support at least N concurrent users"` |
| `risk_tolerance = low` | Strict, no-assumption acceptance criteria |
| `assumption_policy = ask_when_unclear` | Clarification over assumptions |
| `business_criticality = mission_critical` | Downtime/data-loss unacceptable |
| `delivery_preference = lean_mvp` | Essential workflows only, defer non-critical |
| `capabilities.integrations` or chip | Versioned, secure third-party API support |
| selected chips (`audit_logs`, `data_export`, etc.) | Per-chip constraint |
| `known_constraints[]` entries | Pass-through directly |

### Acceptance criteria ✅ — All complete

- [x] Submitting the wizard calls `POST /maf/hello` via `startMafRun()` (verified in DevTools Network)
- [x] Browser navigates to `/run/{run_id}` on success (**not** session_id)
- [x] `GET /runs/{run_id}` responds 200 on the run page
- [x] SSE trace events stream in on the run page
- [x] Existing run page (`RunClient.tsx`) is **not broken**
- [x] Same intake input → same compiled `BriefInput` every time (deterministic: `Set` + `.sort()` in compiler)

---

## Phase UI-3 — Impact Preview Panel

> **Goal:** Make the right-side panel fully reactive and intelligent. Computed **100% in the frontend** — no backend calls.

This is the most "intelligent" part of the new UI. As the user fills the left panel, the right panel reacts.

### Coverage Score — Deductive Model (actual implementation)

> **Note:** The spec described an additive formula (`filled_points / 100`). The actual implementation is **deductive** — starts at 100, deducts for missing required/optional fields, plus extra deductions for cross-field inconsistencies. This makes the score drop noticeably when the user has contradictory selections.

| Section | Max deduction | Triggers |
|---------|-------------|----------|
| Context | 20 | Project name (-8), region (-4), org type (-4), scale (-4) |
| Actors | 15 | Primary users (-7), operator roles (-4), external stakeholders (-4) |
| Capabilities | 20 | No modules (-20), single module (-10) |
| Operations | 15 | No availability (-8), no peak users (-7) |
| Data & Compliance | 15 | No data classes (-8), no regulatory awareness (-7) |
| Quality & Risk | 10 | No quality attributes (-6), no risk/assumption fields (-4) |
| Custom Needs | 5 | Free text with no chips/intents (-5) |
| **Total** | **100** | |

### Dynamic Warnings (cross-field) — `computeWarnings()` in `impactRules.ts`

| Condition | Warning shown |
|-----------|---------------|
| `transaction_data` selected but no Transactions module | ⚠️ "Transaction data selected but no Transactions capability..." |
| `health_data` selected but no Records Management module | ⚠️ "Health data selected but no Records Management..." |
| `availability = 24x7` but Reliability not in top attributes | ⚠️ "24×7 availability selected but Reliability is not a top quality attribute" |
| Financial/transaction data but no regulator/payment stakeholder | ⚠️ "Financial data selected but no regulator or payment provider stakeholder" |
| Custom notes text > 20 chars but no chips/intents selected | ⚠️ "Free text alone may produce generic constraints" |

### Impact Preview rules — `computeImpacts()` in `impactRules.ts`

| Condition | Impact flag |
|-----------|------------|
| `region = uk_eu` | Data protection / consent / retention emphasis |
| `region = pakistan` | National compliance emphasis |
| `data_classes` includes `transaction_data` | Audit + integrity + fraud risk |
| `data_classes` includes `health_data` | Health data confidentiality |
| `availability = 24x7` | HA / failover / monitoring |
| `risk_tolerance = low` | Stricter acceptance criteria |
| `assumption_policy = ask_when_unclear` | Clarification questions enabled |
| `business_criticality = mission_critical` | Mission-critical system warning |
| `offline_mode = true` | Offline + sync required |
| `multi_region = true` | Multi-region deployment |
| `languages.length > 1` | Localization required |
| `audit_logging = true` | Audit logging stories |
| `quality = security` | Security NFRs prioritized |
| Compliance data but no external stakeholders | Suggested stakeholders tip |
| Unknowns textarea filled | Clarification questions enabled tip |

### Acceptance criteria ✅ — All complete

- [x] Coverage ring updates live — deductive model, reacts to each field change
- [x] Cross-field warnings fire correctly via `computeWarnings()`
- [x] Impact flags appear/disappear reactively via `computeImpacts()`
- [x] All computed purely in frontend — zero API calls
- [x] Inconsistency penalty deductions shown as a separate list in coverage panel

---

## Phase UI-4 — Polish & Type Fixes

> **Goal:** Quality-of-life improvements + data model alignment. None require backend changes. ✅ **All complete.**

| Feature | Status | Details |
|---------|--------|---------|
| **Save draft** | ✅ | `localStorage.setItem("aimares_intake_draft_v2", ...)` (versioned key) |
| **Reopen draft** | ✅ | `DraftResumeBanner.tsx` — loads on wizard mount if draft exists, shows "Resume draft?" with age |
| **Clear form** | ✅ | Reset button with confirm dialog |
| **Quality/Gaps type fixes** | ✅ | `GlobalQualitySummary` aligned to MAF fields; `GapPanel.tsx` aligned to real backend shape |
| **Button label** | ✅ | "Generate Structured Requirements" (not "Run L3 Orchestrator") |
| **Keyboard shortcut** | ✅ | Ctrl/Cmd + Enter advances to next step |

### Type fixes (part of Phase UI-3)

#### `apps/ui/src/types/quality.ts` — `GlobalQualitySummary` ✅ Done:
```ts
export interface GlobalQualitySummary {
  avg_invest: number;
  avg_iso: number;
  status: "pass" | "warn" | "fail";
  thresholds_met: boolean;
}
```

#### `apps/ui/src/types/gaps.ts` — actual implemented shape ✅ (matches real backend):

> **Note:** The spec proposed a simplified flat shape. The actual `gaps.ts` implements the real backend `GapReport` structure.

```ts
export interface CoverageSummary {
  journeys_covered: string[];
  journeys_missing: string[];
  roles_covered: string[];
  roles_missing: string[];
  nfr_categories_covered: string[];
  nfr_categories_missing: string[];
}
export interface GapItem {
  type: string;      // "journey" | "role" | "nfr_category" | "duplicate"
  id: string;
  message: string;
  severity: string;  // "high" | "medium" | "low"
}
export interface CoverageResult {
  summary: CoverageSummary;
  gaps: GapItem[];
}
export interface DuplicatePair {
  keep_id: string; drop_id: string;
  score: number;   // backend field is "score" not "similarity"
  strength: "candidate" | "strong";
}
export interface DedupeResult {
  merges: DuplicatePair[];
  clusters: DuplicateCluster[];
}
export interface GapReport {
  dedupe: DedupeResult;
  coverage: CoverageResult;
}
```

#### `apps/ui/src/components/GapPanel.tsx` — field access (matches actual `gaps.ts`) ✅:

| Access path | Note |
|---|---|
| `report.coverage?.summary` | CoverageResult has `.summary` |
| `report.coverage?.gaps` | Gap items list |
| `report.dedupe?.merges` | Duplicate pairs |
| `g.type` | GapItem field |
| `m.score` | DuplicatePair field |

---

## ⚠️ Conflict: New Backend Endpoint vs. Rule 1

An external recommendation suggests sending the full `RequirementsIntakeV1` payload to a **new** `POST /intake/run` backend endpoint, where the backend normalizes it and adapts it to `BriefInput`.

> [!WARNING]
> This approach **violates Rule 1** (backend must remain untouched). It requires a new FastAPI router, a new Pydantic model, DB changes, and a new trace event.

| Approach | Backend changes? | Determinism | Recommended for now? |
|----------|-----------------|-------------|---------------------|
| **Our plan** — compile in UI, call `/maf/hello` | ✅ None | ✅ Fully UI-side | ✅ Yes — safe for current phase |
| **Recommendation** — send to `POST /intake/run` | ❌ New endpoint + model | ✅ Backend normalizes | 🔵 Future option (Phase UI-5) |

**Decision for now:** stick with the UI-compilation approach (Rules 1–4). The backend endpoint can be added later as an optional enhancement once the UI is proven stable.

If you do add it later, the backend must:
1. Accept `RequirementsIntakeV1`  
2. Sort + dedupe all arrays (alphabetical, stable)  
3. Run `IntakeAdapter.to_brief_input(intake)` → `BriefInput`  
4. Emit trace event: `intake_received`  
5. Continue the MAF run as normal

---

## Data Contracts

### `RequirementsIntakeV1` (full wizard state, stays in UI only)

```json
{
  "meta":            { "intake_version", "project_name", "domain", "domain_override" },
  "context":         { "region", "org_type", "system_scale", "deployment_model" },
  "actors":          { "primary_users[]", "operator_roles[]", "external_stakeholders[]", "custom_roles[]" },
  "capabilities":    { "identity_access[]", "records_management[]", "transactions[]", "communication[]", "reporting[]", "integrations[]" },
  "operations":      { "availability", "offline_mode", "languages[]", "peak_concurrent_users", "multi_region" },
  "data_compliance": { "data_classes[]", "audit_logging", "retention_years", "regulatory_awareness", "known_constraints[]", "unknowns" },
  "quality_risk":    { "top_quality_attributes[]", "delivery_preference", "risk_tolerance", "business_criticality", "assumption_policy" },
  "custom_needs":    { "raw_notes", "intent_mode", "intents[]" }
}
```

### `BriefInput` (what backend receives — unchanged)

```ts
{
  title: string;           // = meta.project_name
  scope: string;           // = compileScope(capabilities)
  constraints: string[];   // = compileConstraints(...) sorted + deduped
  domain_hint: "healthcare" | "finance" | "ecommerce" | null;
}
```

---

## Deliverables Checklist

### Phase UI-1 ✅ Complete
- [x] `RequirementsIntakeWizard.tsx` + stepper shell
- [x] All 8 step components (`StepProjectContext`, `StepActors`, `StepCapabilities`, `StepOperations`, `StepDataCompliance`, `StepQualityRisk`, `StepCustomNeeds`, `StepReviewSubmit`)
- [x] `ImpactPreviewPanel.tsx` + `CoverageMeter.tsx` + `DraftResumeBanner.tsx`
- [x] `requirementsIntake.schema.ts` (Zod schema + TS types)
- [x] `compiler.ts` — `compileScope()` + `compileConstraints()` + `compileBriefInput()`
- [x] `impactRules.ts` — `computeImpacts()` + `computeWarnings()`
- [x] `coverageScore.ts` — deductive coverage formula
- [x] `stepValidator.ts` — `computeStepStatuses()` per-step badge logic
- [x] Review step shows compiled `BriefInput` JSON with copy button

### Phase UI-2 ✅ Complete
- [x] `startMafRun()` in `packages/client/src/api.ts`
- [x] Submit wires to `POST /maf/hello`
- [x] Navigate to `/run/{run_id}` on success (PK — **not** session_id)
- [x] Existing run page verified unbroken

### Phase UI-3 ✅ Complete
- [x] Save / restore draft via `localStorage` (key: `aimares_intake_draft_v2`)
- [x] `DraftResumeBanner.tsx` — resume prompt with draft age
- [x] Keyboard shortcut: Ctrl/Cmd+Enter advances step
- [x] Per-step cross-field warnings via `computeWarnings()`
- [x] Impact flags via `computeImpacts()`

### Phase UI-4 ✅ Complete
- [x] `GlobalQualitySummary` type updated to MAF fields
- [x] `gaps.ts` aligned to real backend `GapReport` shape (nested `CoverageResult`, `DedupeResult`)
- [x] `GapPanel.tsx` uses correct field paths
- [x] Button label: "Generate Structured Requirements"
