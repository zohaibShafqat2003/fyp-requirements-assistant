# UI Design Spec — Requirements Intelligence Form

> **Status:** 📋 Planned — Not yet implemented  
> **Location:** `docs/ui/UI_Design_Guide.md`  
> **Style:** Dark mode · Linear/Vercel aesthetic · Engineering intake, not a "project brief"

---

## Design Goals

| Goal | Detail |
|------|--------|
| **Feels like RE intake** | Not a generic project brief |
| **Domain-neutral** | Works for Healthcare / Finance / E-commerce |
| **Guided + free** | Progressive disclosure + freedom section |
| **Fast to fill** | Smart defaults, step-by-step |

**Visual style:** Dark mode primary · Clean cards · Strong spacing · Monospace only for JSON preview · "Engineering" vibe (Linear/Vercel)

---

## Layout

**2-panel split:**

```
┌───────────────────────────────────┬────────────────────────┐
│  Left 70% — Stepper Form          │  Right 30% — Impact    │
│                                   │  Preview + Coverage    │
│  Step cards render here           │  + Warnings            │
└───────────────────────────────────┴────────────────────────┘
```

---

## Top Header

```
Requirements Intelligence Form
"Better inputs → more accurate requirements, less hallucination."

                        [Healthcare 🏥]  [Seed 42 · Temp 0.0]  [Save Draft]
```

---

## Stepper Bar (top of left panel)

```
① Context  ②Actors  ③Capabilities  ④Operations  ⑤Data & Compliance  ⑥Quality & Risk  ⑦Custom Needs
```

Each step badge: ✅ completed · ⚠️ missing · ⭕ not started

---

## Step-by-Step Form

### 🧩 Step 1 — Project Context

**Card: "Project Context"** · 2-column grid

| Field | Control |
|-------|---------|
| Project Name | Text input |
| Domain | Dropdown: `Auto detect` / `Healthcare` / `Finance` / `E-commerce` |
| Region | Dropdown |
| Org Type | Segmented control: Public / Private / NGO |
| System Scale | Dropdown: Small / Medium / Large / Enterprise |
| Deployment | Chips: Cloud · On-prem · Hybrid · Not sure |

> 💡 If Domain = "Auto detect" → hint: *"We'll infer from your selections + text."*

---

### 👥 Step 2 — Actors & Stakeholders

**Card: "Stakeholders & Roles"** · Domain-neutral chip groups

**Primary Users** (chips):  
`End User` · `Operator` · `Admin` · `Manager` · `Support`

**External Stakeholders** (chips):  
`Regulator` · `Payment Provider` · `Third Party Vendor` · `Partner System`

**Custom Roles** (tag input):  
Placeholder: *"Add custom roles e.g., Teller, Vendor, Doctor, Delivery Rider"*

> 📌 *"Missing roles = missing journeys."*

---

### ⚙️ Step 3 — Capabilities

**Card: "Functional Capability Blocks"**

Checkbox tiles (icon + label + short description). Each tile **expands on select** (accordion):

| Module | Sub-options (accordion) |
|--------|------------------------|
| Identity & Access | Registration, Login, RBAC |
| Core Records | Create, Update, History |
| Transactions | Payments/Billing, Refunds, Ledger, Approval workflow |
| Search & Filters | — |
| Notifications | Email, SMS |
| Reporting | Dashboards, Exports |
| Integrations | Third-party API |

> 📌 *"Select only what you want generated. Unselected modules won't produce stories."*

---

### 🛠️ Step 4 — Operations

**Card: "Operational Characteristics"** · 2-column layout

| Field | Control |
|-------|---------|
| Availability | Dropdown: Business hours / Extended / 24×7 |
| Peak concurrent users | Number input |
| Offline mode | Toggle |
| Multi-language | Toggle → shows language tag input |
| Multi-region | Toggle |
| Performance target | Slider: Lean → Strict *(optional)* |

> 📌 *"24×7 + High scale will increase reliability and monitoring requirements."*

---

### 🔐 Step 5 — Data & Compliance

**Card: "Data Classification"** — selectable pill tags:

`PII` · `Sensitive Personal` · `Financial Data` · `Transaction Data` · `Health Data` · `Public Data`

**Card: "Compliance & Audit"**

| Field | Control |
|-------|---------|
| Audit logs required | Toggle |
| Retention period | Dropdown |
| Regulatory awareness | Dropdown: None / Basic / Strict |
| Known constraints | Tag input |
| Unknowns / undecided | Textarea |

> 📌 *"Unknowns will produce clarification questions — not assumptions."*

---

### 🎯 Step 6 — Quality & Risk

**Card: "Quality Priorities"** — pick top 3 (max=3 enforced):

`Security` · `Reliability` · `Performance` · `Usability` · `Scalability` · `Maintainability`

**Card: "Delivery & Risk"**

| Field | Control |
|-------|---------|
| Delivery preference | Segmented: MVP / Balanced / Full Spec |
| Risk tolerance | Dropdown: Low / Medium / High |
| Business criticality | Dropdown: Nice-to-have / Important / Mission-critical |
| Assumption policy | Radio: *Ask when unclear* / *Assume reasonable defaults* |

---

### ✨ Step 7 — Custom Needs (Freedom)

**Card: "Special Requests"**

Large textarea — placeholder examples:
```
"Integrate with EasyPaisa"
"Need vendor portal"
"Prefer on-prem hosting"
"Need audit for regulators"
```

**Quick chips** (domain-neutral, below textarea):  
`Integration required` · `Offline mode` · `Multi-language` · `Audit logs` · `Data export` · `Admin dashboard`

**Advanced toggle:** *"Convert my notes into structured intents"*

- **ON** → shows table preview:

| Type | Extracted need | Priority |
|------|---------------|----------|
| `integration` | Integrate with EasyPaisa | High |
| `localization` | Support Urdu | Medium |

- **OFF** → store as raw notes only

---

## Right Panel — Impact Preview

### Card 1: Coverage Meter 📊
Progress ring + text:
```
Overall coverage: 78%
Missing: External stakeholders, retention period
```

### Card 2: Impact Preview 🔍
Live-updating list:
```
✅ Compliance emphasis: Data protection / audit
✅ NFRs increased: Availability, Reliability
⚠️ Clarification needed: retention period, hosting location
💡 Suggested stakeholders: Regulator, Support
```

### Card 3: Warnings ⚠️
```
⚠ No transaction module selected but transaction data selected
⚠ 24×7 selected but no monitoring/audit preference provided
```

### Card 4: Output Mode
```
○ Lean MVP    ● Balanced    ○ Full Spec
```

---

## Sticky Footer / Submit Bar

```
[ ← Back ]  [ Next → ]                    [ Generate Structured Requirements ]
                              "Inputs will be validated for gaps before generation."
```

---

## Visual Tokens

| Token | Value |
|-------|-------|
| Background | Very dark navy (`#0a0f1e`) |
| Cards | Dark slate (`#111827`) |
| Accent | Indigo/Blue (`#6366f1`) |
| Success | Emerald (`#10b981`) |
| Warning | Amber (`#f59e0b`) |
| Error | Red (`#ef4444`) |
| Border radius | `rounded-xl` |
| Focus | Soft indigo glow |
| Monospace | JSON preview only |

---

## What Changes From Current UI

| Current ❌ | New ✅ |
|-----------|--------|
| Single long form | 7-step stepper |
| Healthcare-biased labels | Abstract roles + tag input |
| `constraints` free text field | Operations + Compliance + Quality sections |
| Generic brief → generic output | Impact Preview panel + coverage score |
| Two-step `createSession` + `startRun` | Single `POST /maf/hello` call |
