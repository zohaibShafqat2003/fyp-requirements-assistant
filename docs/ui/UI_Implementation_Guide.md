# UI Implementation Guide

> **Status:** ✅ Implemented — All phases complete  
> **Location:** `docs/ui/UI_Implementation_Guide.md`  
> **Last Updated:** 2026-02-28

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

### Rule 3 — Form is UI-structured, submission stays `BriefInput` 🔒

The wizard collects rich info, but the final payload sent to backend **must always be:**

```json
{
  "title": "...",
  "scope": "...",
  "constraints": ["..."],
  "domain_hint": "healthcare|finance|ecommerce|null"
}
```

The wizard is purely a UX upgrade. The backend sees the same shape it expects today.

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
const { session_id } = await startMafRun(brief);  // POST /maf/hello
router.push(`/run/${session_id}`);
```

This is the **only** backend-touching change.

### Rule 9 — Don't break the existing run page 🔒

`/run/{session_id}` must continue to work unchanged:
- SSE trace still uses `session_id` ✅
- `GET /download/{session_id}/info` stays the same ✅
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
export async function startMafRun(brief: BriefInput) {
  const resp = await request<OkEnvelope<{ run_id: string; session_id: string }>>(
    "/maf/hello",
    { method: "POST", body: JSON.stringify({ brief }) }
  );
  return resp.data;
}
```

### Fix 2 — `apps/ui/src/app/page.tsx`
Replace the two-step submission with a single `startMafRun` call. Route using the returned `session_id`:
```ts
// OLD:
const session = await createSession(brief);
await startRun(session.session_id, brief);
router.push(`/run/${session.session_id}`);

// NEW:
const { session_id } = await startMafRun(brief);
router.push(`/run/${session_id}`);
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

### Fix 4 — `apps/ui/src/components/GapPanel.tsx`
Fix all wrong object paths (see [Gap 5 in the alignment section](#gap-5----gapreport-type--gappanel-component-high-)):

| Current (❌) | Correct (✅) |
|---|---|
| `report.coverage.summary` | `report.coverage` |
| `report.dedupe.merges` | `report.duplicates` |
| `g.type` | `g.gap_type` |
| `m.score` | `m.similarity` |
| `coverage.journeys_covered` | `coverage.journeys.covered` |
| `coverage.roles_covered` | `coverage.personas.covered` |

### Gate check ✅
- [ ] `POST /maf/hello` called on submit (verified in DevTools Network)
- [ ] Browser navigates to `/run/{session_id}`
- [ ] Live trace events appear on the run page
- [ ] Quality tab shows data without JS errors
- [ ] Gaps tab shows data without JS errors

**Only proceed to Phase UI-1 after all 5 are green.**

---

## Phase UI-1 — Build Wizard (no backend)

> **Goal:** Full stepper UI works and shows compiled `BriefInput` JSON in review step — no backend calls yet.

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
| 8 Review & Submit | shows compiled `BriefInput` JSON + copy button | no backend call yet |

### Acceptance criteria

- [ ] All 8 steps render with correct fields (see `UI_Design_Guide.md`)
- [ ] Impact Preview panel updates live as user fills fields
- [ ] Coverage score = `filled_points / 100` (deterministic formula)
- [ ] Review step shows the compiled `BriefInput` JSON — user can copy it
- [ ] Step validation runs per-step, not only on submit
- [ ] No backend calls made in this phase

---

## Phase UI-2 — Wire Submit to Backend

> **Goal:** Connect the wizard's Generate button to `POST /maf/hello` and navigate to `/run/{session_id}`. This reuses the same Prerequisite Gate fixes — just now wired up through the new wizard instead of the old form.

### Files to modify

#### `packages/client/src/api.ts`
- **Remove** `createSession`, `startRun`
- **Add:**
```ts
export async function startMafRun(brief: BriefInput) {
  const resp = await request<OkEnvelope<{ run_id: string; session_id: string }>>(
    "/maf/hello",
    { method: "POST", body: JSON.stringify({ brief }) }
  );
  return resp.data;
}
```
- Keep `getSession`, `getBundleLinks` as-is

#### `apps/ui/src/app/page.tsx`
- Replace the existing brief form with `<RequirementsIntakeWizard />`
- Wizard's `onSubmit` calls `startMafRun(compiledBrief)` and navigates to `/run/{session_id}`

#### `apps/ui/src/components/intake/StepReviewSubmit.tsx`
- Wire `Generate` button to `startMafRun`
- Show spinner while pending
- On success: `router.push(/run/${session_id})`
- On error: show error message with `run_id` if available (crash recovery hint)

### Compiler functions (`lib/intake/compiler.ts`)

```ts
// Deterministic scope sentence from selected capability blocks
export function compileScope(capabilities: Capabilities): string

// Deterministic sorted + deduped constraints array
export function compileConstraints(
  context: Context,
  operations: Operations,
  dataCompliance: DataCompliance,
  qualityRisk: QualityRisk,
  customNeeds: CustomNeeds
): string[]

// Final BriefInput ready for /maf/hello
export function compileBriefInput(intake: RequirementsIntakeV1): BriefInput
```

### Constraint template map (stable, pre-defined)

```ts
const CONSTRAINT_TEMPLATES = {
  "region:uk_eu":           "Comply with GDPR-style data protection requirements.",
  "region:usa":             "Comply with relevant US data privacy regulations.",
  "availability:24x7":      "System must support 24×7 availability with incident handling.",
  "data:pii":               "PII must be encrypted at rest and in transit.",
  "data:transaction_data":  "Transaction data must be integrity-protected and auditable.",
  "risk_tolerance:low":     "Acceptance criteria must be strict with minimal assumptions.",
  "offline_mode:true":      "System must support offline operation with sync on reconnect.",
  "multi_region:true":      "System must support multi-region deployment.",
}
```

### Acceptance criteria

- [ ] Submitting the wizard calls `POST /maf/hello` (verify in DevTools Network)
- [ ] Browser navigates to `/run/{session_id}` on success
- [ ] SSE trace events stream in on the run page
- [ ] Existing run page (`RunClient.tsx`) is **not broken**
- [ ] Same intake input → same compiled `BriefInput` every time (determinism check)

---

## Phase UI-3 — Impact Preview Panel

> **Goal:** Make the right-side panel fully reactive and intelligent. Computed **100% in the frontend** — no backend calls.

This is the most "intelligent" part of the new UI. As the user fills the left panel, the right panel reacts.

### Coverage Score

Deterministic formula — same inputs always give same score:

| Section | Points |
|---------|--------|
| Context | 20 |
| Actors | 15 |
| Capabilities | 20 |
| Operations | 15 |
| Data & Compliance | 15 |
| Quality & Risk | 10 |
| Custom Needs | 5 |
| **Total** | **100** |

### Dynamic Warnings (cross-field)

| Condition | Warning shown |
|-----------|---------------|
| `transaction_data` selected but no Transactions module | ⚠️ "Transaction capability not selected — stories won't be generated for it" |
| `availability = 24x7` | 💡 "HA + failover + monitoring will be required" |
| No external stakeholders + regulatory data selected | ⚠️ "No regulator role added — compliance stories may be incomplete" |
| Custom needs text but no chips selected | ⚠️ "Free text without chips may produce generic constraints" |

### Impact Preview rules

| Condition | Impact flag |
|-----------|------------|
| `region = UK/EU` | Data protection / consent / retention emphasis |
| `data_classes` includes `transaction_data` | Audit + integrity + fraud risk |
| `availability = 24x7` | HA / failover / monitoring |
| `risk_tolerance = low` | Stricter acceptance criteria |
| `assumption_policy = ask_when_unclear` | Clarification questions enabled |

### Acceptance criteria

- [ ] Coverage ring updates live as each field is filled
- [ ] Cross-field warnings fire correctly
- [ ] Impact flags appear and disappear reactively
- [ ] All computed purely in frontend — no API calls

---

## Phase UI-4 — Polish & Type Fixes

> **Goal:** Quality-of-life improvements + data model alignment. None require backend changes.

| Feature | Details |
|---------|---------|
| **Save draft** | `localStorage.setItem("intake_draft", JSON.stringify(intake))` |
| **Reopen draft** | Load on wizard mount if draft exists; show "Resume draft?" banner |
| **Quality/Gaps type fixes** | `GlobalQualitySummary` + `GapPanel` field mismatches (already in Prerequisite Gate) |
| **Button relabel** | "Run L3 Orchestrator" → "Generate Requirements" |

### Type fixes (part of Phase UI-3)

#### `apps/ui/src/types/quality.ts` — update `GlobalQualitySummary`:
```ts
export interface GlobalQualitySummary {
  avg_invest: number;
  avg_iso: number;
  status: "pass" | "warn" | "fail";
  thresholds_met: boolean;
}
```

#### `apps/ui/src/types/gaps.ts` — align with MAF `GapReport`:
```ts
export interface CoverageSummary {
  journeys: { covered: string[]; missing: string[] };
  personas: { covered: string[]; missing: string[] };
  nfr_categories: { covered: string[]; missing: string[] };
}
export interface GapItem {
  gap_type: "journey" | "persona" | "nfr_category";
  severity: "high" | "med" | "low";
  message: string;
}
export interface DuplicatePair {
  keep_id: string; drop_id: string; similarity: number; strength: "candidate" | "strong";
}
export interface GapReport {
  coverage: CoverageSummary;
  gaps: GapItem[];
  duplicates: DuplicatePair[];
}
```

#### `apps/ui/src/components/GapPanel.tsx` — field mapping fixes:

| Current (❌) | Correct (✅) |
|---|---|
| `report.coverage.summary` | `report.coverage` |
| `report.dedupe.merges` | `report.duplicates` |
| `report.dedupe.clusters` | *(remove)* |
| `g.type` | `g.gap_type` |
| `m.score` | `m.similarity` |
| `coverage.journeys_covered` | `coverage.journeys.covered` |
| `coverage.roles_covered` | `coverage.personas.covered` |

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

### Phase UI-1
- [ ] `RequirementsIntakeWizard.tsx` + stepper shell
- [ ] All 8 step components
- [ ] `ImpactPreviewPanel.tsx` + `CoverageMeter.tsx`
- [ ] `requirementsIntake.schema.ts` (Zod)
- [ ] `compiler.ts` — `compileScope()` + `compileConstraints()` + `compileBriefInput()`
- [ ] `impactRules.ts` — deterministic impact preview
- [ ] `coverageScore.ts` — section point formula
- [ ] Domain suggestion packs (healthcare / finance / ecommerce)
- [ ] Review step shows compiled `BriefInput` JSON with copy button

### Phase UI-2
- [ ] `startMafRun()` in `packages/client/src/api.ts`
- [ ] Submit wires to `POST /maf/hello`
- [ ] Navigate to `/run/{session_id}` on success
- [ ] Existing run page verified unbroken

### Phase UI-3 (optional)
- [ ] Save / restore draft via `localStorage`
- [ ] Per-step cross-field warnings
- [ ] `GlobalQualitySummary` type fix
- [ ] `GapReport` type + `GapPanel` field fixes
- [ ] Button label update
