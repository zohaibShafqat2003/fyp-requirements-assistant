# UI Implementation Reference — AIMARES Intake → Domain-Reactive Builder

> **Status:** ✅ Fully Implemented — Phases A, B, C complete  
> **Location:** `docs/ui/UI_Design_Guide.md`  
> **Last Updated:** 2026-03-04  
> **Style:** Dark mode · Linear/Vercel aesthetic · Domain-reactive engineering intake

---

## Table of Contents

1. [Design Goals](#design-goals)
2. [Architecture Overview](#architecture-overview)
3. [Two Operating Modes](#two-operating-modes)
4. [Guided Mode — 7-Step Wizard](#guided-mode--7-step-wizard)
5. [Expert Mode](#expert-mode)
6. [Architectural Consequences Panel](#architectural-consequences-panel)
7. [Domain Config — Single Source of Truth](#domain-config--single-source-of-truth)
8. [IntakeV2 Schema](#intakev2-schema)
9. [Consequence Engine](#consequence-engine)
10. [Compiler V2 — IntakeV2 → RichBrief](#compiler-v2--intakev2--richbrief)
11. [RichBrief Contract](#richbrief-contract)
12. [Backend Integration](#backend-integration)
13. [Draft Persistence](#draft-persistence)
14. [Visual Tokens](#visual-tokens)
15. [What Changed From V1 UI](#what-changed-from-v1-ui)

---

## Design Goals

| Goal | Detail |
|------|--------|
| **Domain-reactive** | Healthcare / Finance / E-commerce modules, roles, and consequences change based on domain selection |
| **Two audiences** | Students use Guided (wizard), SaaS devs use Expert (single-screen editor) |
| **Deterministic** | No live LLM during intake; same input always produces the same `RichBrief` output |
| **Anti-hallucination** | Structured `RichBrief` seeds BA, LeadDev agents with roles, capabilities, quality flags — no guessing |
| **Consequence panel** | Right panel shows implications, risks, and missing items computed from a rule engine |

**Visual style:** Dark mode primary · Clean cards · Strong spacing · Monospace only for JSON preview

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                  RequirementsIntakeWizard.tsx                        │
│                                                                      │
│  Header: [Mode Toggle] [Domain Badge] [Save Draft] [Clear]          │
│                                                                      │
│  ┌──────────────────────────────────┐  ┌─────────────────────────┐ │
│  │  Left 70%                        │  │  Right 30%              │ │
│  │  Guided: 7-step animated wizard  │  │  ArchitecturalConsequences│ │
│  │  Expert: Split editor + preview  │  │  + CompletenessMeter    │ │
│  └──────────────────────────────────┘  └─────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Two Operating Modes

Set via `IntakeV2.mode: "guided" | "expert"` (top-level switch).

| | Guided Mode | Expert Mode |
|---|---|---|
| **Target user** | Students, first-time users | SaaS developers, power users |
| **Layout** | 7-step animated wizard | Split: textarea left + structured preview right |
| **Input method** | Chip selectors, toggles, cards | Paste PRD / notes / Jira epics |
| **Normalize** | N/A | "Normalize" button → keyword parser extracts suggestions |
| **Output** | Same `RichBrief` | Same `RichBrief` |

Toggle: `ModeToggle.tsx` — switching to Guided resets to Step 1.  
Expert mode disclaimer: *"Normalize extracts suggestions; you confirm them."*

---

## Guided Mode — 7-Step Wizard

**File:** `components/intake/RequirementsIntakeWizard.tsx` (orchestrator)  
**Step components:** `components/intake/stepsV2/*.tsx`  
**Transitions:** `framer-motion` slide-in/fade animations between steps.  
**Navigation:** Back/Next buttons + `Cmd+Enter` advances.  
**Progress bar:** `completionPct` from `computeStepStatusesV2()`.

### Step 1 — North Star ⭐

**File:** `stepsV2/StepNorthStar.tsx`

| Field | Control | Schema key |
|-------|---------|-----------|
| Project Name | Text input (required) | `north_star.project_name` |
| Primary Objective | Textarea (required) | `north_star.primary_objective` |
| Success Metrics | Chip input | `north_star.success_metrics[]` |
| Target Audience | Chips: students / staff / customers / admins / regulators | `north_star.audience[]` |
| Region | Dropdown: Pakistan / US / UK & EU / Middle East / Other | `north_star.region?` |

> Primary Objective drives architecture decisions (DB schema, API design, quality priorities). Region feeds deterministic compliance rules in the consequence engine.

---

### Step 2 — Domain 🎯

**File:** `stepsV2/StepDomain.tsx`

Three domain cards — select exactly one:
- 🏥 **Healthcare** — EHR, Telemedicine, Prescriptions, Appointments
- 💰 **Finance** — KYC/AML, Ledger, Transactions, Payments, Statements
- 🛒 **E-commerce** — Catalog, Cart, Checkout, Orders, Inventory, Returns

Schema key: `domain: "healthcare" | "finance" | "ecommerce" | null`

**Sticky behavior:** Once selected, a domain badge appears in the header and the domain lock persists unless explicitly changed. Changing domain resets `capabilities` and `roles`.

---

### Step 3 — Users & Roles 👥

**File:** `stepsV2/StepRoles.tsx`

Domain-suggested roles displayed as chips (loaded from `DOMAIN_CONFIGS[domain].suggested_roles`).  
Custom roles added via chip input.

| Schema key | Value |
|-----------|-------|
| `roles.selected[]` | Domain-suggested chips selected by user |
| `roles.custom[]` | Free-text custom roles (typed + Enter) |

> Role selections are compiled into `rich_brief.roles[]` — the Business Analyst agent uses these directly to seed story personas, preventing hallucinated roles.

---

### Step 4 — Capabilities 🧩

**File:** `stepsV2/StepCapabilities.tsx`

Domain-suggested module cards from `DOMAIN_CONFIGS[domain].modules`:

| Domain | Module Examples |
|--------|----------------|
| Healthcare | ehr, telemedicine, prescriptions, appointments |
| Finance | kyc_aml, ledger, transactions, payments, statements |
| E-commerce | catalog, cart, checkout, orders, inventory, returns |

**Each selected module expands** to capture:
- Must-have flows (suggested chips + custom)
- Integrations (chips)
- Edge cases (textarea)

**Custom Capability escape hatch:** Always visible "Add Custom Capability" — generates ID as `custom:<slug>` (e.g., `custom:vendor_portal`).

**Completeness indicator:** Each selected module shows "Pick at least 1 flow" until a flow is chosen — feeds `MissingItem[]` in the consequence engine.

Schema key: `capabilities[]` — array of `CapabilityItemSchema`:
```ts
{
  module_id: string;        // from DOMAIN_CONFIGS id OR "custom:<slug>"
  label?: string;
  selected_flows?: string[];
  custom_flows?: string[];
  integrations?: string[];
  edge_cases?: string;
}
```

---

### Step 5 — Quality & Constraints 🔍

**File:** `stepsV2/StepQualityConstraints.tsx`

Four sections of toggles and inputs:

**🔐 Security:**
- RBAC, MFA, Audit Logs, Rate Limits (toggles)

**📊 Performance:**
- Target latency (ms), concurrent users (number input), caching (toggle)

**🧱 Reliability:**
- Availability: 24×7 / 99.9% / 99.5% / business hours (radio)
- Backups, Disaster Recovery, Monitoring (toggles)

**📜 Compliance & Integrations:**
- Compliance level: standard / enhanced / strict (radio)
- Payment provider, SMS/email, external API (toggles)

Schema key: `quality` — nested `QualitySecuritySchema`, `QualityPerformanceSchema`, `QualityReliabilitySchema`, `QualityComplianceSchema`, `QualityIntegrationsSchema`

---

### Step 6 — Output Mode 📦

**File:** `stepsV2/StepOutputMode.tsx`

**Output Pack** (radio):
- `stories` — User Stories Pack
- `spec` — Requirements Spec Pack
- `build` — Build Pack

**Depth** (radio):
- `quick` — Quick Draft
- `standard` — Standard (default)
- `detailed` — Detailed

**Max Stories** (chip selector):
- 10 / 20 (default) / 30

Schema keys: `output.pack`, `output.depth`, `output.max_stories`

---

### Step 7 — Review & Generate ✅

**File:** `stepsV2/StepReviewGenerate.tsx`

- Summary of the compiled `RichBrief` payload (read-only)
- Collapsible raw JSON preview (monospace)
- **Generate Requirements** button — gated by `canSubmit(intake)`:
  - `project_name` not empty
  - `primary_objective` not empty
  - `domain` selected
  - at least one capability chosen

---

## Expert Mode

**File:** `components/intake/ExpertModeEditor.tsx`

```
┌──────────────────────────────┬──────────────────────────────┐
│  Left: Raw Input Editor      │  Right: Structured Preview   │
│                              │                              │
│  [Domain selector — required]│  Extracted roles             │
│                              │  Extracted modules           │
│  Textarea: paste PRD /       │  Inferred constraints        │
│  notes / Jira epics          │                              │
│                              │                              │
│  [Normalize]  [Apply All]    │  [Generate]                  │
└──────────────────────────────┴──────────────────────────────┘
```

**Normalize button** — runs deterministic keyword parser (`parsePreview()`):
- Extracts roles from domain role list + common nouns
- Extracts modules from `DOMAIN_CONFIGS[domain].modules` labels + synonyms
- Extracts quality flags from keywords: `24/7`, `SLA`, `audit`, `RBAC`, `MFA`, `latency`
- Disclaimer: *"Normalize extracts suggestions; you confirm them."*

**Apply All** — populates `intake.roles`, `intake.capabilities`, `intake.quality` with extracted suggestions. User confirms, then can adjust before generating.

---

## Architectural Consequences Panel

**File:** `components/intake/ArchitecturalConsequences.tsx`  
Replaces the old `ImpactPreviewPanel.tsx`.  
All content is **100% deterministic** — zero LLM calls. Uses `CompletenessMeter` for the score visual.

### Sections (always visible, live-updating)

| Section | Icon | Content |
|---------|------|---------|
| Missing / Required | ⚠️ | Items that must be filled to submit |
| Derived Entities | 🗄 | DB tables implied by selected capabilities |
| Security | 🛡 | Security implications from quality flags |
| Performance | ⚡ | Latency/concurrency warnings |
| Reliability | 📊 | Availability → RPO/RTO requirements |
| Compliance | 📋 | Region + domain → regulatory reminders |
| Suggestions | 💡 | Tips based on current state |

### Example Rules (deterministic)

```
Finance + payments → PCI DSS reminder
Finance + US → AML/KYC reminders
Healthcare + EHR + audit_logs → HIPAA audit access reminder
24×7 availability → RPO/RTO definition required (MissingItem)
24×7 availability → HA/DR recommendations
Strict compliance + no audit_logs → audit logging required (MissingItem)
```

### CompletenessMeter

**File:** `components/common/CompletenessMeter.tsx`  
SVG animated progress bar + per-section breakdown.  
Score computed by `computeCompleteness()` from `lib/intake/consequenceEngine.ts`.

---

## Domain Config — Single Source of Truth

**File:** `apps/ui/src/lib/domainConfig.ts`

Exported constants:
- `DOMAIN_CONFIG_VERSION = "2026-03-04"` — version pin for determinism
- `DOMAIN_CONFIGS: Record<DomainId, DomainConfig>` — per-domain data

Each `DomainConfig` contains:

```ts
{
  id: DomainId,
  label: string,
  suggested_roles: string[],
  modules: ModuleConfig[],         // each with id, label, entities[], suggested_flows[], integration_hints[]
  compliance_defaults: string[],
  consequence_rules: ConsequenceRule[],
}
```

**Entity hints per module** — used by LeadDev agent to generate DB structure:

| Module | Entities |
|--------|---------|
| `ehr` | Patient, Encounter, Medication, Allergy |
| `transactions` | Transaction, Ledger, LedgerEntry, TransactionStatus |
| `payments` | Payment, Invoice, Refund |
| `catalog` | Product, Category, ProductVariant |
| `orders` | Order, OrderItem, OrderStatus |

**Adding a new domain:** Add one entry to `DOMAIN_CONFIGS` — UI forms, consequence rules, and entity hints all derive from it automatically.

Helper functions: `getDomainConfig(id)`, `getModuleConfig(domainId, moduleId)`, `slugifyCustomModule(label)`.

---

## IntakeV2 Schema

**File:** `apps/ui/src/lib/contracts/intakeSchemaV2.ts`

```ts
const IntakeV2Schema = z.object({
  _meta: z.object({
    intake_version:        z.literal("v2"),
    domain_config_version: z.string(),
    compiler_version:      z.literal("v2"),
  }),
  mode:         z.enum(["guided", "expert"]),
  domain:       DomainEnum.nullable(),
  north_star:   NorthStarSchema,
  roles:        RolesSchema,
  capabilities: z.array(CapabilityItemSchema),
  quality:      QualitySchema,          // nested security/performance/reliability/compliance
  output:       OutputPrefsSchema,
  expert_raw:   z.string().optional(),  // Expert mode: raw pasted text
});
```

**Defaults:** `DEFAULT_INTAKE_V2` — fully initialized from schema `.parse({})`.  
**Draft key:** `"aimares_intake_v2_draft"` (auto-saved on every change).  
**Validation:** `canSubmit(intake)` — requires project_name, primary_objective, domain, ≥1 capability.  
**Step progress:** `computeStepStatusesV2(intake)` — returns per-step `done | warn | empty` badges.

### Version Pins

| Field | Value | Purpose |
|-------|-------|---------|
| `intake_version` | `"v2"` | Schema version |
| `domain_config_version` | `"2026-03-04"` | Config snapshot pin |
| `compiler_version` | `"v2"` | Compiler version |

Pins enable: "same input → same output" verification over time, and silent migration detection on load.

---

## Consequence Engine

**File:** `apps/ui/src/lib/intake/consequenceEngine.ts`

Pure deterministic function — no async, no LLM.

### Facts Builder

```ts
function buildFacts(intake: IntakeV2): DomainFacts {
  return {
    domain:          intake.domain,
    module_ids:      new Set(intake.capabilities.map(c => c.module_id)),
    all_roles:       allRoles(intake),
    availability:    intake.quality.reliability.availability,
    audit_logs:      intake.quality.security.audit_logs,
    rbac:            intake.quality.security.rbac,
    payment_provider:intake.quality.integrations.payment_provider,
    region:          intake.north_star.region,
    concurrent_users:intake.quality.performance.concurrent_users,
    compliance_level:intake.quality.compliance.compliance_level,
    // ... more facts
  };
}
```

### Rule System

```ts
type ConsequenceRule = {
  id: string;
  trigger: RuleTrigger;       // { domain?, module_id?, availability?, region?, ... }
  category: ConsequenceCategory;
  consequence: string;
};
```

Rules live in `DOMAIN_CONFIGS[domain].consequence_rules` (domain-specific) and `GLOBAL_RULES` (cross-domain).

### Missing Items (T4 compliance)

`computeMissing(intake, facts)` produces `MissingItem[]`:

| Condition | Missing Item |
|-----------|-------------|
| `project_name` empty | "Project name is required" |
| `primary_objective` empty | "Primary objective is required" |
| `domain` null | "Domain selection is required" |
| No roles | "At least one role must be selected" |
| No capabilities | "At least one capability is required" |
| Capability with no flows | "Module has no flows selected" |
| Finance + payments, no payment_provider | "Enable Payment Provider integration" |
| 24×7 + no monitoring | "Monitoring required for 24×7 systems" |
| **24×7 availability** | **"Define RPO and RTO for 24×7 system"** |
| Strict compliance + no audit_logs | "Audit logging required for strict compliance" |

### Derived Entities

`computeConsequences()` reads `DOMAIN_CONFIGS[domain].modules[*].entities` for each selected capability and surfaces them as `DerivedEntity[]` for display in the panel.

---

## Compiler V2 — IntakeV2 → RichBrief

**File:** `apps/ui/src/lib/intake/compilerV2.ts`

Pure function: `compileRichBrief(intake: IntakeV2): RichBrief`

### Determinism Guarantees

| Technique | Implementation |
|-----------|---------------|
| Sorted roles | `sortedSet([...selected, ...custom])` |
| Sorted capabilities | sorted by `module_id` |
| Sorted constraints | alphabetical deduplication |
| Stable pack values | `output.pack ?? "stories"` |

### Constraint Sources

Constraints are compiled from:
1. `quality.security` — RBAC / MFA / audit / rate-limiting toggles → RBAC enforcement string, etc.
2. `quality.performance` — latency target, concurrent users → performance SLA constraint
3. `quality.reliability` — availability → HA/DR constraint
4. `quality.compliance` — compliance level → compliance constraint
5. `quality.integrations` — payment provider, SMS → integration constraint

All fed through `sortedSet()` before writing to `rich_brief.constraints[]`.

### Backward-Compatible Scope

`compileScope(intake)` builds a human-readable scope sentence for backward compat:  
*"This system enables [roles], supports [capabilities], with [quality flags]."*

---

## RichBrief Contract

**Shared type** — `packages/contracts/src/index.ts` (`RichBriefSchema`)

```ts
{
  schema_version:        "v2",
  domain_config_version: string,
  compiler_version:      "v2",

  title:             string,
  primary_objective: string,
  domain:            string,
  region?:           string,
  roles:             string[],           // sorted, deduped
  capabilities:      RichBriefCapability[],  // with module_id, entity_hints, flows
  constraints:       string[],           // sorted, deduped
  quality_flags:     RichBriefQualityFlags,  // security/performance/reliability toggles
  output_pack:       string,
  depth:             string,
  max_stories:       number,
  success_metrics:   string[],

  // Backward compat
  scope:        string,
  domain_hint?: string,
}
```

`RichBriefCapability` includes `entity_hints: string[]` derived from `DOMAIN_CONFIGS`.

---

## Backend Integration

### HTTP Call

```ts
// packages/client/src/api.ts
export async function startMafRun(richBrief: RichBrief) {
// POST /maf/hello
  // Body: { rich_brief: RichBrief }
// Response: OkEnvelope<{ run_id: string; session_id: string }>
}
```

The UI now sends `rich_brief` (not the old `brief`). The backend router derives a backward-compatible `brief` from `rich_brief` internally.

### Router Handling (`apps/api/routers/maf.py`)

```python
class MafHelloRequest(BaseModel):
    brief:      dict[str, Any] | None = None
    rich_brief: dict[str, Any] | None = None   # V2 path

# Priority: rich_brief > brief
if req.rich_brief and req.rich_brief.get("schema_version") == "v2":
    # Derive backward-compatible brief from rich_brief
    brief = {
        "title":       rich_brief.get("title", "Untitled"),
        "scope":       rich_brief.get("primary_objective", ""),
        "constraints": rich_brief.get("constraints", []),
        "domain_hint": rich_brief.get("domain"),
    }
    # Pass both to run_with_maf
```

### RunState V2 Fields (`apps/api/maf/state/contracts.py`)

New fields injected when `rich_brief.schema_version == "v2"`:

| Field | Type | Purpose |
|-------|------|---------|
| `rich_roles` | `list[str] \| None` | Sorted roles from intake |
| `rich_capabilities` | `list[dict] \| None` | Capabilities with module_id, flows, entity hints |
| `rich_quality_flags` | `dict \| None` | Security/performance/reliability toggles |
| `output_pack` | `str \| None` | `"stories"` / `"spec"` / `"build"` |
| `depth` | `str \| None` | `"quick"` / `"standard"` / `"detailed"` |
| `max_stories` | `int \| None` | 10 / 20 / 30 |
| `primary_objective` | `str \| None` | Raw primary objective text |
| `rich_brief_schema_version` | `str \| None` | `"v2"` when V2 path used |

### Agent Consumption of V2 Fields

**Business Analyst AF Agent** (`af/agents/business_analyst.py`):
- `rich_roles` → seeds story personas (no hallucinated roles)
- `rich_capabilities` → builds "Selected Capabilities" block in system prompt
- `primary_objective` → grounds story generation purpose
- `max_stories` → controls story count output

**Lead Dev AF Agent** (`af/agents/leaddev_agent.py`):
- `rich_quality_flags` → builds "Required NFR Controls" block (RBAC, MFA, audit specifics)
- `rich_capabilities` → builds "Capability Entity Hints" block (DB/endpoint structure without guessing)

### Full Data Flow

```
User fills Intake (Guided or Expert mode)
       │
       ▼
IntakeV2 (Zod, useState)
  └─ auto-saved to localStorage ("aimares_intake_v2_draft")
  └─ DraftResumeBanner loads on next visit
       │
       │  compileRichBrief()
       ▼
RichBrief { schema_version: "v2", roles[], capabilities[], quality_flags, ... }
       │
       │  POST /maf/hello  { rich_brief }
       ▼
Backend MAF router
  └─ derives legacy brief internally
  └─ injects rich fields into RunState
       │
       │  run_with_maf()
       ▼
MAF Pipeline (agents use rich_roles, rich_capabilities, rich_quality_flags)
       │
       ▼
{ run_id, session_id }
  └─ router.push(`/run/${run_id}`)
```

---

## Draft Persistence

```ts
// Auto-saved on every intake state change
localStorage.setItem("aimares_intake_v2_draft",    JSON.stringify(intake));
localStorage.setItem("aimares_intake_v2_draft_ts", Date.now().toString());

// DraftResumeBanner shows if draft has a project_name:
// "You have an unsaved draft · 5m ago"  [Resume Draft]  [Start Fresh]

// Draft cleared on: successful submit · "Start Fresh" · "Clear Form"
```

---

## Visual Tokens

| Token | CSS variable | Value |
|-------|-------------|-------|
| Page background | `--page` | Very dark navy (`#0a0f1e`) |
| Card background | `--card` | Dark slate (`#111827`) |
| Accent | `--accent` / `--accent-solid` | Indigo/Blue (`#6366f1`) |
| Success | `--success` | Emerald (`#10b981`) |
| Warning | `--warning` | Amber (`#f59e0b`) |
| Error/Danger | `--danger` | Red (`#ef4444`) |
| Border radius | — | `rounded-xl` |
| Focus | — | Soft indigo glow (`--btn-glow`) |
| Monospace | — | JSON preview only |

Input/textarea/select elements have `border-width: 1px; border-style: solid; border-color: var(--border)` enforced globally in `globals.css` (Tailwind preflight resets borders to 0).

---

## What Changed From V1 UI

| Old V1 ❌ | New V2 ✅ |
|----------|----------|
| 8-step wizard with generic fields | 7-step domain-reactive wizard + Expert mode |
| `RequirementsIntake` schema (8 sections, legacy) | `IntakeV2` schema with version pins |
| `ImpactPreviewPanel` (coverage ring + impact flags) | `ArchitecturalConsequences` — typed rule engine, derived entities, compliance reminders |
| `CoverageMeter.tsx` | `CompletenessMeter.tsx` (generic, reusable, moved to `components/common/`) |
| `compileBriefInput()` → old `Brief` | `compileRichBrief()` → `RichBrief` with version pins |
| `{ brief: { title, scope, constraints[], domain_hint? } }` | `{ rich_brief: { schema_version, roles[], capabilities[], quality_flags, ... } }` |
| No domain config file | `lib/domainConfig.ts` — single source of truth for all 3 domains |
| Single-mode wizard | Two modes: Guided (7-step) + Expert (split editor) |
| Domain steps had hardcoded content | Domain config drives suggested roles, modules, consequence rules, entity hints |
| Old draft key `"aimares_intake_draft_v2"` | New draft key `"aimares_intake_v2_draft"` (schema change) |
| No consequence engine | `lib/intake/consequenceEngine.ts` — facts builder + typed rule system |
| Backend only accepted `brief` | Backend accepts `rich_brief`, derives `brief` internally |
| Agents guessed roles/entities from prompt | Agents receive `rich_roles`, `rich_capabilities`, `rich_quality_flags` from `RunState` |
| Missing `story_id` in AF gap stories could crash VALIDATE | `_apply_af_gap_actions` now calls `canonicalize_stories()` |
| `aggregate_scores` only checked `avg_invest` for warn | Warn now requires both `avg_invest ≥ 3.8` AND `avg_iso ≥ 3.0` |
