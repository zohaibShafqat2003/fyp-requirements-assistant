# AIMARES — UI Architecture & Component Reference

> **Status:** ✅ Fully Implemented  
> **Last Updated:** 2026-02-28  
> **Build:** Passes clean — 0 TypeScript errors

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Data Flow](#data-flow)
3. [File Map](#file-map)
4. [Theme System](#theme-system)
5. [Wizard Shell](#wizard-shell)
6. [Step 1 — Project Context](#step-1--project-context)
7. [Step 2 — Actors & Roles](#step-2--actors--roles)
8. [Step 3 — Capabilities](#step-3--capabilities)
9. [Step 4 — Operations](#step-4--operations)
10. [Step 5 — Data & Compliance](#step-5--data--compliance)
11. [Step 6 — Quality & Risk](#step-6--quality--risk)
12. [Step 7 — Custom Needs](#step-7--custom-needs)
13. [Step 8 — Review & Submit](#step-8--review--submit)
14. [Impact Preview Panel](#impact-preview-panel)
15. [Coverage Scoring](#coverage-scoring)
16. [Compiler (Intake → BriefInput)](#compiler-intake--briefinput)
17. [Step Validator](#step-validator)
18. [Draft Persistence](#draft-persistence)
19. [Reusable UI Primitives](#reusable-ui-primitives)
20. [Backend Integration](#backend-integration)
21. [Type Contracts](#type-contracts)

---

## Architecture Overview

```
┌──────────────────── Browser ────────────────────────┐
│                                                      │
│  layout.tsx                                          │
│    ├── ThemeProvider (dark/light context)             │
│    ├── NavBar (logo + ☀/🌙 toggle + nav links)      │
│    └── page.tsx                                      │
│          └── RequirementsIntakeWizard                 │
│                ├── Header (progress bar, save, clear) │
│                ├── Stepper bar (8 tabs with badges)   │
│                ├── Step content (1 of 8 steps)        │
│                ├── Bottom nav (Back / Next)            │
│                └── ImpactPreviewPanel (right sidebar)  │
│                      ├── CoverageMeter (ring + bars)  │
│                      ├── Impact flags (reactive)       │
│                      ├── Cross-field warnings          │
│                      └── Output mode selector          │
│                                                      │
│  On submit:                                          │
│    compiler.ts → BriefInput                          │
│    packages/client/api.ts → POST /maf/hello          │
│    router.push(/run/{session_id})                    │
└──────────────────────────────────────────────────────┘
```

The wizard is a **client-only** multi-step form. It collects structured project information across 8 steps, then compiles it **deterministically** into a `BriefInput` JSON payload for the backend. The backend receives the same shape it has always expected — the wizard is purely a UX upgrade.

---

## Data Flow

```mermaid
graph LR
    subgraph "User Fills Steps"
        S1["Step 1: Context"] --> State
        S2["Step 2: Actors"] --> State
        S3["Step 3: Capabilities"] --> State
        S4["Step 4: Operations"] --> State
        S5["Step 5: Compliance"] --> State
        S6["Step 6: Quality"] --> State
        S7["Step 7: Custom Needs"] --> State
    end
    State["RequirementsIntake<br/>(Zod-validated)"]
    State --> CV["coverageScore.ts"]
    State --> IR["impactRules.ts"]
    State --> SV["stepValidator.ts"]
    State --> Compiler["compiler.ts"]
    CV --> Panel["ImpactPreviewPanel"]
    IR --> Panel
    SV --> Badges["Stepper Badges<br/>done / warn / empty"]
    Compiler --> Brief["BriefInput JSON"]
    Brief --> API["POST /maf/hello"]
    API --> Run["/run/{session_id}"]
```

**Key principle:** Every computation (coverage, impacts, warnings, compilation) happens **entirely in the browser**. No backend calls are made until the user clicks "Generate".

---

## File Map

### Components (`apps/ui/src/components/`)

| File | Purpose |
|------|---------|
| `ThemeProvider.tsx` | Dark/light context + `localStorage` persistence |
| `NavBar.tsx` | Global nav bar with AIMARES logo and theme toggle |
| `intake/RequirementsIntakeWizard.tsx` | Main wizard shell: stepper, navigation, draft management |
| `intake/ImpactPreviewPanel.tsx` | Right sidebar: coverage, impacts, warnings, output mode |
| `intake/CoverageMeter.tsx` | SVG progress ring + per-section bar chart |
| `intake/DraftResumeBanner.tsx` | "Resume draft?" banner with age display |
| `intake/steps/StepProjectContext.tsx` | Step 1: project name, domain, region, org type, scale |
| `intake/steps/StepActors.tsx` | Step 2: users, operators, stakeholders, custom roles |
| `intake/steps/StepCapabilities.tsx` | Step 3: expandable capability module tiles |
| `intake/steps/StepOperations.tsx` | Step 4: availability, users, offline, languages |
| `intake/steps/StepDataCompliance.tsx` | Step 5: data classes, audit, retention, unknowns |
| `intake/steps/StepQualityRisk.tsx` | Step 6: quality attributes, delivery, risk, assumptions |
| `intake/steps/StepCustomNeeds.tsx` | Step 7: free text + chips + structured intents |
| `intake/steps/StepReviewSubmit.tsx` | Step 8: compiled JSON preview, stats, submit |
| `intake/ui/StepCard.tsx` | Card wrapper with title + hint |
| `intake/ui/MultiSelectChips.tsx` | Chip selector with optional max enforcement |
| `intake/ui/TagInput.tsx` | Tag input with Enter/comma to add, Backspace to delete |
| `intake/ui/ToggleField.tsx` | Toggle switch row with label and hint |

### Logic (`apps/ui/src/lib/`)

| File | Purpose |
|------|---------|
| `contracts/requirementsIntake.schema.ts` | Zod schema, TypeScript types, default state |
| `intake/compiler.ts` | `compileBriefInput()` — deterministic scope + constraints |
| `intake/coverageScore.ts` | `computeCoverage()` — deductive scoring formula |
| `intake/impactRules.ts` | `computeImpacts()` + `computeWarnings()` |
| `intake/stepValidator.ts` | `computeStepStatuses()` — per-step done/warn/empty |
| `suggestions/healthcare.ts` | Domain-specific suggestion hints |
| `suggestions/finance.ts` | Domain-specific suggestion hints |
| `suggestions/ecommerce.ts` | Domain-specific suggestion hints |

### Backend Client (`packages/client/src/`)

| File | Purpose |
|------|---------|
| `api.ts` | `startMafRun(brief)` → `POST /maf/hello` |

---

## Theme System

**File:** `ThemeProvider.tsx` + `globals.css`

The app supports **dark mode** (default) and **light mode**, toggled via the ☀/🌙 button in the nav bar.

### How It Works

1. `ThemeProvider` wraps the app in `layout.tsx`
2. On mount, reads `aimares_theme` from `localStorage` (default: `"dark"`)
3. Adds `.dark` or `.light` class to `<html>`
4. All components use **CSS custom properties**: `var(--card)`, `var(--text-1)`, `var(--accent)`, etc.

### Token Palette

| Token | Dark Value | Light Value | Usage |
|-------|-----------|-------------|-------|
| `--page` | `#0d1117` | `#ffffff` | Page background |
| `--nav` | `#010409` | `#f6f8fa` | Nav bar background |
| `--card` | `#161b22` | `#ffffff` | Card backgrounds |
| `--border` | `#30363d` | `#d0d7de` | All borders |
| `--text-1` | `#e6edf3` | `#1f2328` | Primary text |
| `--text-2` | `#c9d1d9` | `#32383f` | Secondary text |
| `--text-3` | `#8b949e` | `#656d76` | Labels, hints |
| `--accent` | `#58a6ff` | `#0969da` | Links, active states |
| `--accent-solid` | `#1f6feb` | `#0969da` | Buttons, badge fills |
| `--success` | `#3fb950` | `#1a7f37` | Done badges, pass states |
| `--warning` | `#d29922` | `#9a6700` | Warn badges, warnings |
| `--danger` | `#f85149` | `#cf222e` | Error states |

---

## Wizard Shell

**File:** `RequirementsIntakeWizard.tsx`

The wizard manages:

| Feature | Behavior |
|---------|----------|
| **State** | Single `RequirementsIntake` object (Zod-validated), updated via `updateIntake(partial)` |
| **Stepper** | 8 horizontal tabs with numbered circle badges (blue=active, green=done, amber=warn, gray=empty) |
| **Progress bar** | Shows `completionPct` = `(doneSteps / 8) × 100` with glowing blue fill |
| **Save button** | Saves to `localStorage` with "Saved! ✓" feedback for 2 seconds |
| **Clear button** | Double-confirm ("Clear all?" → Yes/No), resets to `DEFAULT_INTAKE` |
| **Draft banner** | On mount, if draft exists → shows "Resume Draft" / "Start Fresh" banner |
| **Bottom nav** | Back / Next buttons; "Ctrl+Enter to advance" hint |
| **Keyboard** | `Ctrl+Enter` advances to next step |
| **Scroll** | Auto-scrolls to top when changing steps |
| **Domain badge** | Shows domain chip in header when manually set (e.g., "healthcare 🏷️") |

---

## Step 1 — Project Context

**File:** `StepProjectContext.tsx`  
**Card Title:** "Project Context"

| Field | Type | Values |
|-------|------|--------|
| Project Name | Text input | Free text (min 2 chars) |
| Domain | Select dropdown | Auto detect, Healthcare, Finance, E-commerce |
| Region | Select dropdown | Pakistan, USA, UK/EU, Middle East, Other |
| System Scale | Select dropdown | Small (<50), Medium (50–500), Large (500–5k), Enterprise (5k+) |
| Organization Type | Button group | Public, Private, NGO/Non-profit |
| Deployment Preference | MultiSelectChips | Cloud, On-prem, Hybrid, Not sure |

**Behavior:**
- Domain defaults to "Auto detect" (empty string). When set to a value, `domain_override = true` and the compiler includes it as `domain_hint` in the output.
- Region selection triggers compliance-specific constraints in the compiler (e.g., UK/EU → GDPR constraint).

---

## Step 2 — Actors & Roles

**File:** `StepActors.tsx`  
**Card Title:** "Stakeholders & Roles"

| Field | Type | Values |
|-------|------|--------|
| Primary Users | MultiSelectChips | End User, Operator, Admin, Manager, Support |
| Operator Roles | MultiSelectChips | Admin, Support Staff, Data Entry, Supervisor |
| External Stakeholders | MultiSelectChips | Regulator, Payment Provider, Third Party Vendor, Partner System |
| Custom Roles | TagInput | Free text (Enter to add) |

**Behavior:**
- When a domain is selected (e.g., healthcare), a hint appears under Custom Roles with domain-specific examples: "Healthcare examples: Doctor, Nurse, Lab Technician, Patient"
- Selected actors feed into the `compileScope()` function — they become part of the scope sentence.
- Missing stakeholders when compliance data is selected triggers a cross-field warning.

---

## Step 3 — Capabilities

**File:** `StepCapabilities.tsx`  
**Card Title:** "Functional Capability Blocks"

7 predefined modules with expand/collapse:

| Module | Icon | Sub-options |
|--------|------|-------------|
| Identity & Access | 🔐 | Registration, Login/Auth, RBAC, MFA |
| Core Records | 📁 | Create, Update/Edit, History/Audit Trail, Archive/Soft Delete |
| Transactions | 💳 | Payments/Billing, Refunds, Ledger/History, Approval Workflow |
| Search & Filters | 🔍 | Full-text Search, Advanced Filters, Sorting |
| Notifications | 🔔 | Email, SMS, In-app, Push |
| Reporting | 📊 | Dashboards, Data Exports, Scheduled Reports |
| Integrations | 🔗 | Third-party API, Webhooks, Payment Gateway |

**Behavior:**
- Each module is a checkbox tile. Checking it expands the sub-options.
- Selected modules are stored as `{ moduleId: string[] }` where the array contains selected sub-options.
- The counter shows "N modules selected" in accent color.
- Selected modules determine the **scope sentence**: "System supports identity & access, record management, transactions…"

---

## Step 4 — Operations

**File:** `StepOperations.tsx`  
**Card Title:** "Operational Requirements"

| Field | Type | Values |
|-------|------|--------|
| System Availability | Select | Business Hours, Extended, 24×7 |
| Peak Concurrent Users | Number input | Free integer |
| Offline Mode | ToggleField | On/Off |
| Multi-Region | ToggleField | On/Off |
| Languages | TagInput | Defaults to `["English"]` |

**Behavior:**
- Selecting `24×7` triggers an HA impact flag in the preview panel and generates the constraint: "System must support 24×7 availability with incident handling."
- Toggling Offline Mode generates: "System must support offline operation with sync on reconnect."
- Multi-region generates: "System must support multi-region deployment."
- Adding languages beyond English generates a localization constraint.

---

## Step 5 — Data & Compliance

**File:** `StepDataCompliance.tsx`  
**Card Title:** "Data Classification" + "Compliance & Audit"

| Field | Type | Values |
|-------|------|--------|
| Data Classes | Toggle tiles | PII, Sensitive Personal, Financial Data, Transaction Data, Health Data, Public Data |
| Audit Logging | ToggleField | On/Off |
| Retention Period | Select | 1, 3, 5, 7, 10 years |
| Regulatory Awareness | Select | None, Basic, Strict |
| Known Constraints | TagInput | Free text |
| Unknowns | Textarea | Free text |

**Behavior:**
- Each data class selected adds a specific constraint (e.g., "PII must be encrypted at rest and in transit").
- Selecting health or financial data without adding Regulator in Step 2 triggers a cross-field warning.
- Unknowns text (>10 chars) triggers a "Clarification Questions Enabled" impact flag.
- Audit logging → adds audit trail constraint.

---

## Step 6 — Quality & Risk

**File:** `StepQualityRisk.tsx`  
**Card Title:** "Quality Priorities" + "Delivery & Risk"

| Field | Type | Values |
|-------|------|--------|
| Top Quality Attributes | MultiSelectChips (max 3) | Security, Reliability, Performance, Usability, Scalability, Maintainability |
| Delivery Preference | Button group | Lean MVP, Balanced, Full Spec |
| Risk Tolerance | Select | Low, Medium, High |
| Business Criticality | Select | Nice to have, Important, Mission critical |
| Assumption Policy | Radio cards | Ask when unclear, Assume defaults |

**Behavior:**
- Quality attributes are capped at 3. Counter shows "N remaining" or "✓ Max selected".
- Each selected quality attribute generates a matching NFR constraint (e.g., security → authentication + authorization constraint).
- Low risk tolerance → "Acceptance criteria must be strict with minimal assumptions."
- Mission critical → triggers a warning-severity impact flag.
- Assumption policy feeds into impact flags (clarification mode on/off).
- Delivery preference is shown in the ImpactPreviewPanel's output mode selector.

---

## Step 7 — Custom Needs

**File:** `StepCustomNeeds.tsx`  
**Card Title:** "Special Requests" + "Structured Intents"

| Field | Type | Values |
|-------|------|--------|
| Raw Notes | Textarea | Free text |
| Quick Categories | MultiSelectChips | Integration, Offline, Multi-language, Audit logs, Data export, Admin dashboard |
| Intent Mode | ToggleField | Manual / Auto-extract |
| Intents Grid | Editable table | Type, Description, Priority, Uncertainty |

**Behavior:**
- **Auto-extract mode:** As the user types notes, keywords are matched against 7 patterns (integration, localization, hosting, security, reporting, workflow, constraint) and automatically creates structured intents.
- **Manual mode:** User adds intents row-by-row via "+ Add intent manually".
- Quick chips (e.g., `integration_required`) generate deterministic constraints.
- Free text without chips or intents triggers a warning: "Free text alone may produce generic constraints."

### Intent Types

`integration` | `localization` | `hosting` | `security` | `reporting` | `workflow` | `constraint` | `other`

---

## Step 8 — Review & Submit

**File:** `StepReviewSubmit.tsx`  
**Card Title:** (no card — dashboard layout)

### Stats Strip (4 cards)
| Metric | Source |
|--------|--------|
| Constraints | `brief.constraints.length` |
| Scope Words | Word count of `brief.scope` |
| Modules | Count of `selected_modules` |
| Domain | `brief.domain_hint` or "Auto" |

### Content Sections
| Section | Description |
|---------|-------------|
| **Project + Modules** | Title and selected module labels (human-readable) |
| **Compiled Scope** | Deterministic scope sentence with word count |
| **Generated Constraints** | Numbered list of all compiled constraints |
| **BriefInput JSON** | Full JSON payload with Copy button |
| **Warnings** | Steps with incomplete fields (warn status) |

### Submit Button
- Label: "⚡ Generate Structured Requirements"
- Disabled if: no title OR no modules selected
- On click: calls `startMafRun(compiledBrief)`, shows spinner, navigates to `/run/{session_id}` on success

---

## Impact Preview Panel

**File:** `ImpactPreviewPanel.tsx`  
**Location:** Right sidebar (sticky, scrolls with content on mobile)

The panel updates **live** as the user fills any field in any step. It contains 4 sections:

### 1. Coverage Score
- SVG ring with percentage (green ≥70, amber ≥40, red <40)
- Per-section bar chart (Context, Actors, Capabilities, Operations, Data & Compliance, Quality & Risk, Custom Needs)
- Missing fields listed as chips
- Inconsistency deductions shown as warnings

### 2. Impact Flags (14 rules)

| Condition | Flag |
|-----------|------|
| Region = UK/EU | Data Protection Emphasis |
| Region = Pakistan | National Compliance Emphasis |
| Data includes transaction_data | Audit + Integrity Required |
| Data includes health_data | Health Data Confidentiality |
| Availability = 24×7 | HA / Failover Required |
| Risk tolerance = low | Strict Acceptance Criteria |
| Assumption = ask_when_unclear | Clarification Mode On |
| Criticality = mission_critical | Mission-Critical System |
| Offline mode = true | Offline + Sync Required |
| Multi-region = true | Multi-Region Deployment |
| Languages > 1 | Localization Required |
| Audit logging = true | Audit Logging Stories |
| Security in top attributes | Security NFRs Prioritized |
| Compliance data + no stakeholders | Suggested Stakeholders |

### 3. Cross-Field Warnings (5 rules)

| Condition | Warning |
|-----------|---------|
| transaction_data selected, no Transactions module | Stories won't be generated |
| health_data selected, no Records module | Patient record stories missing |
| 24×7 availability, reliability not in top attributes | Inconsistency |
| Financial data, no regulator/payment stakeholder | Missing stakeholder |
| Free text notes, no chips or intents | May produce generic constraints |

### 4. Output Mode Selector
Shows which delivery preference is active (Lean MVP / Balanced / Full Spec) with a glowing indicator.

---

## Coverage Scoring

**File:** `coverageScore.ts`

Deductive model: starts at 100, subtracts for missing fields.

### Section Weights

| Section | Max Points |
|---------|-----------|
| Context | 20 |
| Actors | 15 |
| Capabilities | 20 |
| Operations | 15 |
| Data & Compliance | 15 |
| Quality & Risk | 10 |
| Custom Needs | 5 |
| **Total** | **100** |

### Cross-Field Deductions
Additional points are subtracted for inconsistencies (e.g., 24×7 availability without reliability as a quality attribute deducts 3 points).

### Return Shape
```ts
interface CoverageResult {
  sections: { label: string; pct: number }[];
  total: number;           // 0–100
  missing: string[];       // human-readable field names
  inconsistencies: string[]; // cross-field deduction messages
}
```

---

## Compiler (Intake → BriefInput)

**File:** `compiler.ts`

### `compileBriefInput(intake) → BriefInput`

The compiler transforms the full `RequirementsIntake` (7 sections, ~30 fields) into:

```ts
{
  title: string;            // normalizeTitle(project_name)
  scope: string;            // deterministic sentence from actors + capabilities
  constraints: string[];    // sorted, deduped
  domain_hint?: string;     // only if user manually set domain
}
```

### Title Normalization
- Trims whitespace  
- Capitalizes first letter of each word  
- Strips trailing punctuation

### Scope Compilation
Builds a sentence like:
> "System supports identity & access, record management, and transactions for End User, Admin, and Doctor roles."

Sources: `selected_modules` keys → module labels + `primary_users` + `custom_roles`.

### Constraint Sources (7 rule categories)

| # | Source | Example Output |
|---|--------|----------------|
| 1 | **Region** | "Comply with GDPR-style data protection requirements." |
| 2 | **Operations** (availability, offline, multi-region) | "System must support 24×7 availability with incident handling." |
| 3 | **Data classification** (per selected class) | "PII must be encrypted at rest and in transit." |
| 4 | **Quality attributes** (per selected attribute) | "System must enforce strong authentication…" |
| 5 | **Risk tolerance** | "Acceptance criteria must be strict with minimal assumptions." |
| 6 | **Custom chips** | "System must include integration capabilities." |
| 7 | **Structured intents** (high priority) | User-defined intent text |

All constraints are **alphabetically sorted** and **deduplicated** before output.

---

## Step Validator

**File:** `stepValidator.ts`

Returns an array of 8 statuses, one per step:

| Status | Badge | Condition |
|--------|-------|-----------|
| `done` | ✓ green | All required + optional fields filled |
| `warn` | ! amber | Required fields filled, but some optional fields missing |
| `empty` | N gray | Primary required field empty or nothing selected |

### Per-Step Logic

| Step | Required for `done` | `warn` if missing |
|------|--------------------|--------------------|
| Context | `project_name` | Region, org type, scale |
| Actors | ≥1 primary user | Custom roles, stakeholders |
| Capabilities | ≥1 module selected | Sub-options |
| Operations | Availability set | Users, languages |
| Compliance | ≥1 data class | Audit, retention, constraints |
| Quality | ≥1 attribute | Delivery, risk, criticality |
| Custom | Notes or chips | Intents |
| Review | Title + modules | Incomplete steps |

---

## Draft Persistence

**File:** Logic embedded in `RequirementsIntakeWizard.tsx`

| Action | Behavior |
|--------|----------|
| **Auto-save** | Every field change saves to `localStorage` via `saveDraft()` |
| **Manual save** | "Save" button in header, shows "Saved! ✓" for 2s |
| **On mount** | If draft exists with a non-empty project name → show `DraftResumeBanner` |
| **Resume** | Loads draft data into state, dismisses banner |
| **Start fresh** | Clears localStorage, dismisses banner |
| **Clear form** | Requires double-confirm, resets to `DEFAULT_INTAKE`, clears storage |
| **On submit** | Clears draft after successful `POST /maf/hello` |

**Storage keys:** `aimares_intake_draft_v2` (JSON), `aimares_intake_draft_ts` (timestamp)

---

## Reusable UI Primitives

### StepCard
Wrapper for each step's content. Provides a bordered card with title and optional hint text.

### FieldGroup
Label + hint + children wrapper for form fields.

### MultiSelectChips
Horizontal chip buttons for multi-select. Supports optional `max` enforcement (chips become disabled when max reached).

### TagInput
Text input that converts typed text into tags on Enter, comma, or Tab. Backspace removes the last tag. Each tag is a removable chip.

### ToggleField
Row with label, hint text, and an iOS-style toggle switch. Toggle fills with accent color when active.

---

## Backend Integration

**File:** `packages/client/src/api.ts`

### `startMafRun(brief: Brief)`
```ts
POST /maf/hello
Body: { brief: { title, scope, constraints, domain_hint? } }
Response: { data: { run_id, session_id } }
```

After successful response, the wizard:
1. Clears the draft from localStorage
2. Navigates to `/run/{session_id}`
3. The existing run page streams SSE trace events

### Other endpoints (unchanged)
- `getSession(sessionId)` → `GET /sessions/{id}`
- `getBundleLinks(sessionId)` → `GET /download/{id}`

---

## Type Contracts

### RequirementsIntake (UI-only state)
```ts
{
  context:         { project_name, domain, domain_override, region?, org_type?, system_scale?, deployment_model? }
  actors:          { primary_users[], operator_roles[], external_stakeholders[], custom_roles[] }
  capabilities:    { selected_modules: Record<string, string[]> }
  operations:      { availability?, peak_concurrent_users?, offline_mode, languages[], multi_region }
  data_compliance: { data_classes[], audit_logging, retention_years?, regulatory_awareness?, known_constraints[], unknowns? }
  quality_risk:    { top_quality_attributes[] (max 3), delivery_preference?, risk_tolerance?, business_criticality?, assumption_policy? }
  custom_needs:    { raw_notes?, intent_mode, selected_chips[], intents[] }
}
```

### BriefInput (sent to backend)
```ts
{
  title: string;
  scope: string;
  constraints: string[];
  domain_hint?: "healthcare" | "finance" | "ecommerce";
}
```

### QualityReport (received from backend)
```ts
{
  story_qualities: StoryQuality[];
  global_summary: { avg_invest, avg_iso, status, thresholds_met };
  ambiguities: AmbiguityFinding[];
}
```

### GapReport (received from backend)
```ts
{
  coverage: { journeys: { covered[], missing[] }, personas: { covered[], missing[] }, nfr_categories: { covered[], missing[] } };
  gaps: { gap_type, severity, message }[];
  duplicates: { keep_id, drop_id, similarity, strength }[];
}
```
