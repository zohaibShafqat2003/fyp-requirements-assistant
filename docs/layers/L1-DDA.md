# L1 — Domain-Driven Agent (DDA) Layer

> **Purpose**: Transform a user brief into domain knowledge structures and dynamic agents  
> **Outputs**: `DomainPack` + `AgentKit` → consumed by L2 (RAG) and L3 (Orchestrator)

---

## Table of Contents

1. [Overview](#1-overview)
2. [Responsibilities](#2-responsibilities)
3. [Input & Output Contracts](#3-input--output-contracts)
4. [Internal Components](#4-internal-components)
5. [Detection Algorithm](#5-detection-algorithm)
6. [Agent Factory](#6-agent-factory)
7. [API Endpoints](#7-api-endpoints)
8. [Folder Structure](#8-folder-structure)
9. [Implementation Roadmap](#9-implementation-roadmap)
10. [Testing Strategy](#10-testing-strategy)
11. [Definition of Done](#11-definition-of-done)
12. [Future Extensions](#12-future-extensions)

---

## 1. Overview

The L1 layer is the **domain intelligence engine** of AIMARES. It receives a raw brief and produces:

| Output       | Description                                                |
|--------------|------------------------------------------------------------|
| `DomainPack` | Detected domain, journey, ontology reference, confidence   |
| `AgentKit`   | Dynamic domain agents (DDAs) with roles, personas, KP bindings |
| Routing Hints| Optional metadata to help L3/L4 decide agent sequencing    |

This layer enables the system to **understand the problem domain** (e.g., Hospital, Banking, LMS) and **automatically generate** the domain-specific agent set required for requirements engineering.

### Determinism Guarantee

L1 adheres to the RULES.md determinism contract:

- **Rules-first detection**: No LLM calls in the critical path (v1)
- **Stable outputs**: Same brief + same catalogs → identical `DomainPack` + `AgentKit`
- **Versioned artifacts**: All outputs include `version` field
- **Trace events**: Every detection decision is logged

---

## 2. Responsibilities

### 2.1 Domain Detection

| Task                | Description                                      |
|---------------------|--------------------------------------------------|
| Read catalogs       | Load `domain_catalog.yaml` and journey files     |
| Keyword matching    | Match strong keywords and domain synonyms        |
| Journey detection   | Identify journey via verb matching               |
| Confidence scoring  | Calculate match confidence (0.0–1.0)             |
| Return `DomainPack` | Deterministic, versioned output                  |

### 2.2 Ontology Binding

| Task                | Description                                      |
|---------------------|--------------------------------------------------|
| Load ontology       | Read `.yaml` for selected domain                 |
| Extract entities    | Roles, entities, attributes, constraints         |
| Version binding     | Use stable versioning (v1, v2...)                |
| Return reference    | `ontology_ref` for downstream layers             |

### 2.3 Agent Factory

| Task                | Description                                      |
|---------------------|--------------------------------------------------|
| Build DDAs          | Create dynamic agents per domain role            |
| Assign personas     | Role-specific persona descriptions               |
| Attach guardrails   | Constraints on agent capabilities                |
| Bind knowledge packs| Link `kp_ids` for domain knowledge               |
| Produce `AgentKit`  | Complete agent configuration for L3              |

### 2.4 API Exposure

L1 exposes HTTP endpoints for both programmatic and UI consumption.

---

## 3. Input & Output Contracts

> All contracts follow RULES.md deterministic object shapes.

### 3.1 Input: `BriefInput`

```json
{
  "title": "Hospital Management System",
  "scope": "Patients book appointments, doctors manage prescriptions, staff generate bills.",
  "constraints": ["HIPAA-like privacy", "audit logging"],
  "domain_hint": null
}
```

| Field         | Type              | Required | Description                          |
|---------------|-------------------|----------|--------------------------------------|
| `title`       | `string`          | ✅       | System name (min 3 chars)            |
| `scope`       | `string`          | ✅       | Functionality description (min 10 chars) |
| `constraints` | `string[]`        | ❌       | Non-functional requirements hints    |
| `domain_hint` | `string \| null`  | ❌       | Optional domain override             |

### 3.2 Output: `DomainPack`

```json
{
  "domain": "Hospital Management",
  "journey": "opd",
  "ontology_ref": "hospital-v1",
  "confidence": 0.92,
  "rationale": "Strong keyword match: doctor, patient, appointment, prescription",
  "evidence": ["doctor", "patient", "appointment", "prescription"],
  "version": 1
}
```

| Field          | Type       | Description                                    |
|----------------|------------|------------------------------------------------|
| `domain`       | `string`   | Detected domain name                           |
| `journey`      | `string`   | Primary journey ID                             |
| `ontology_ref` | `string`   | Reference to ontology file (e.g., `hospital-v1`) |
| `confidence`   | `number`   | Detection confidence (0.0–1.0)                 |
| `rationale`    | `string`   | Human-readable explanation                     |
| `evidence`     | `string[]` | Matched keywords/signals                       |
| `version`      | `number`   | Schema version (increment on changes)          |

### 3.3 Output: `AgentConfig`

```json
{
  "id": "agent.patient",
  "role": "Patient",
  "persona": "Represents patient needs and pain points",
  "goals": ["Book appointments", "View status", "Track bills"],
  "guardrails": ["Cannot modify clinical notes", "Cannot override payments"],
  "kp_ids": ["kp:hospital:roles:patient"],
  "tools": [],
  "triggers": [],
  "version": 1
}
```

| Field        | Type       | Description                                 |
|--------------|------------|---------------------------------------------|
| `id`         | `string`   | Unique agent identifier (semantic ID)       |
| `role`       | `string`   | Role name from ontology                     |
| `persona`    | `string`   | Agent persona description                   |
| `goals`      | `string[]` | What this agent tries to achieve            |
| `guardrails` | `string[]` | Constraints on agent behavior               |
| `kp_ids`     | `string[]` | Knowledge pack references                   |
| `tools`      | `string[]` | Available tools (empty for v1)              |
| `triggers`   | `string[]` | Event triggers (empty for v1)               |
| `version`    | `number`   | Schema version                              |

### 3.4 Output: `AgentKit`

```json
{
  "domain_pack": { "...DomainPack" },
  "agents": [
    { "...AgentConfig" }
  ],
  "policies": ["clinical_billing_separation"],
  "routing_hints": {},
  "version": 1
}
```

| Field          | Type            | Description                           |
|----------------|-----------------|---------------------------------------|
| `domain_pack`  | `DomainPack`    | Nested domain detection result        |
| `agents`       | `AgentConfig[]` | Array of dynamic domain agents        |
| `policies`     | `string[]`      | Domain-specific policy IDs            |
| `routing_hints`| `object`        | Optional metadata for L3/L4 sequencing |
| `version`      | `number`        | Schema version                        |

---

## 4. Internal Components

### 4.1 Utilities: Catalog & KP Loaders

**Location**: `apps/api/dda/utils.py`

Encapsulate YAML/MD loading so detector and factory stay clean.

#### YAML Loaders

```python
def load_domain_catalog() -> dict:
    """Load domain_catalog.yaml and return parsed dict."""
    ...

def load_hospital_journeys() -> dict:
    """Load hospital_journeys.yaml and return parsed dict."""
    ...

def load_ontology(domain: str, version: int = 1) -> dict:
    """Load ontology YAML for given domain and version."""
    ...
```

#### Knowledge Pack Loaders

```python
def load_kp_text(kp_id: str) -> str:
    """Load markdown content for a knowledge pack by ID."""
    ...

def list_kp_ids_for_role(domain: str, role: str) -> list[str]:
    """List all KP IDs associated with a role in a domain."""
    ...
```

**Purpose**: Any part of L1 can call these helpers instead of touching the filesystem directly.

### 4.2 Domain Catalog

**Location**: `apps/api/dda/catalog/domain_catalog.yaml`

```yaml
version: 1
domains:
  - id: hospital
    name: "Hospital Management"
    synonyms:
      - "hospital management system"
      - "HMS"
      - "clinic management"
      - "healthcare system"
    strong_keywords:
      - "patient"
      - "doctor"
      - "appointment"
      - "lab"
      - "ward"
      - "prescription"
      - "billing"
    standards:
      - "HL7"
      - "FHIR"
      - "ICD-10"
      - "HIPAA"
    journeys_file: "hospital_journeys.yaml"
    ontology_ref: "hospital-v1"
```

**Schema Rules**:
- `id`: Lowercase, hyphenated (e.g., `hospital`, `banking`, `lms`)
- `strong_keywords`: Minimum 5 keywords per domain
- `standards`: Industry standards that strongly indicate domain

### 4.3 Journey Catalog

**Location**: `apps/api/dda/catalog/hospital_journeys.yaml`

```yaml
version: 1
domain: hospital
journeys:
  - id: opd
    name: "Outpatient Visit"
    description: "Patient books appointment, consults doctor, receives prescription"
    verbs:
      - "book"
      - "schedule"
      - "consult"
      - "visit"
      - "prescribe"
    stages:
      - "registration"
      - "appointment"
      - "consultation"
      - "prescription"
      - "billing"

  - id: ipd
    name: "Inpatient Admission"
    description: "Patient admitted, ward assigned, daily rounds, discharge"
    verbs:
      - "admit"
      - "discharge"
      - "transfer"
      - "assign"
    stages:
      - "admission"
      - "ward_assignment"
      - "treatment"
      - "discharge"

  - id: labs
    name: "Laboratory Tests"
    description: "Doctor orders test, sample collected, results reported"
    verbs:
      - "test"
      - "sample"
      - "report"
    stages:
      - "order"
      - "collection"
      - "processing"
      - "reporting"

  - id: billing
    name: "Billing & Payments"
    description: "Generate bills, process payments, handle refunds"
    verbs:
      - "pay"
      - "invoice"
      - "charge"
      - "refund"
    stages:
      - "bill_generation"
      - "payment_processing"
      - "receipt_issuance"
```

### 4.4 Ontology Store

**Location**: `apps/api/dda/ontology/hospital-v1.yaml`

```yaml
version: 1
domain: hospital
description: "Hospital Management System ontology - MVP scope"

entities:
  - id: patient
    description: "A person receiving medical care"
    attributes:
      - { name: "mrn", type: "string", description: "Medical Record Number" }
      - { name: "name", type: "string", description: "Full name" }
      - { name: "dob", type: "date", description: "Date of birth" }
      - { name: "contact", type: "string", description: "Phone/email" }
      - { name: "insurance_id", type: "string", description: "Insurance reference" }

  - id: appointment
    description: "Scheduled consultation between patient and doctor"
    attributes:
      - { name: "id", type: "uuid", description: "Unique identifier" }
      - { name: "datetime", type: "datetime", description: "Scheduled time" }
      - { name: "patient_id", type: "uuid", description: "Patient reference" }
      - { name: "doctor_id", type: "uuid", description: "Doctor reference" }
      - { name: "status", type: "enum", values: ["scheduled", "confirmed", "completed", "cancelled"] }
      - { name: "type", type: "enum", values: ["consultation", "follow_up", "emergency"] }

  - id: prescription
    description: "Medication order issued by doctor"
    attributes:
      - { name: "id", type: "uuid", description: "Unique identifier" }
      - { name: "patient_id", type: "uuid", description: "Patient reference" }
      - { name: "doctor_id", type: "uuid", description: "Prescribing doctor" }
      - { name: "items", type: "array", description: "List of medications" }
      - { name: "issued_at", type: "datetime", description: "Issue timestamp" }

  - id: bill
    description: "Financial charge for services"
    attributes:
      - { name: "id", type: "uuid", description: "Unique identifier" }
      - { name: "patient_id", type: "uuid", description: "Patient reference" }
      - { name: "items", type: "array", description: "Line items" }
      - { name: "total", type: "decimal", description: "Total amount" }
      - { name: "status", type: "enum", values: ["pending", "paid", "overdue"] }

roles:
  - id: patient
    name: "Patient"
    description: "End user receiving medical services"
    capabilities:
      - "book_appointment"
      - "view_appointments"
      - "view_prescriptions"
      - "view_bills"
      - "make_payment"
    restrictions:
      - "cannot_modify_clinical_notes"
      - "cannot_access_other_patient_data"

  - id: doctor
    name: "Doctor"
    description: "Medical professional providing care"
    capabilities:
      - "view_patient_records"
      - "create_prescription"
      - "update_diagnosis"
      - "order_tests"
      - "manage_appointments"
    restrictions:
      - "cannot_modify_billing_records"
      - "cannot_access_financial_reports"

  - id: clerk
    name: "Clerk"
    description: "Administrative staff handling registration and billing"
    capabilities:
      - "register_patient"
      - "schedule_appointment"
      - "generate_bill"
      - "process_payment"
      - "print_receipts"
    restrictions:
      - "cannot_modify_clinical_notes"
      - "cannot_access_medical_records"

  - id: staff
    name: "Staff"
    description: "General hospital staff (nurses, technicians)"
    capabilities:
      - "view_schedule"
      - "update_patient_vitals"
      - "assist_procedures"
    restrictions:
      - "cannot_prescribe_medications"
      - "cannot_modify_billing"

constraints:
  - id: clinical_billing_separation
    description: "Clinical and billing operations must be segregated"
    type: "separation_of_duties"

  - id: patient_data_privacy
    description: "Patient data accessible only to authorized roles"
    type: "access_control"

  - id: audit_trail
    description: "All clinical actions must be logged"
    type: "compliance"
```

### 4.5 Knowledge Packs (KP)

**Location**: `apps/api/dda/kp/hospital/`

Knowledge packs provide role-specific domain knowledge as markdown files.

#### `kp_index.yaml`

```yaml
version: 1
domain: hospital
packs:
  - id: "kp:hospital:roles:patient"
    file: "roles_patient.md"
    tags: ["role", "patient", "booking", "billing"]

  - id: "kp:hospital:roles:doctor"
    file: "roles_doctor.md"
    tags: ["role", "doctor", "clinical", "prescription"]

  - id: "kp:hospital:roles:clerk"
    file: "roles_clerk.md"
    tags: ["role", "clerk", "registration", "billing"]

  - id: "kp:hospital:roles:staff"
    file: "roles_staff.md"
    tags: ["role", "staff", "support", "vitals"]

  - id: "kp:hospital:policies:clinical_billing"
    file: "policy_clinical_billing.md"
    tags: ["policy", "separation", "compliance"]
```

#### `roles_patient.md`

```markdown
# kp:hospital:roles:patient

## Capabilities
- Patients can book, reschedule, and cancel appointments.
- Patients may view their own appointment history.
- Patients can view bills but cannot edit charges.
- Patients can make online payments for outstanding bills.
- Patients may request prescription refills through the portal.

## Restrictions
- Patients cannot view other patients' data.
- Patients cannot modify clinical notes or diagnoses.
- Patients cannot override billing amounts.
- Patients cannot access internal staff schedules.

## Common Pain Points
- Difficulty finding available appointment slots.
- Confusion about billing charges.
- Delays in receiving test results.
- Lack of visibility into prescription status.

## Acceptance Criteria Patterns
- "Patient receives confirmation within 30 seconds of booking."
- "Patient can view appointment status in real-time."
- "Patient receives notification when prescription is ready."
```

#### `roles_doctor.md`

```markdown
# kp:hospital:roles:doctor

## Capabilities
- Doctors can view and update patient medical records.
- Doctors can create and modify prescriptions.
- Doctors can order laboratory tests.
- Doctors can manage their own appointment schedule.
- Doctors can add clinical notes to patient visits.

## Restrictions
- Doctors cannot modify billing records.
- Doctors cannot access financial reports.
- Doctors cannot change hospital administrative policies.
- Doctors cannot access other doctors' patient lists without permission.

## Common Requirements
- Quick access to patient history during consultation.
- Ability to prescribe from a drug formulary.
- Alerts for drug interactions and allergies.
- Integration with lab systems for test results.

## Acceptance Criteria Patterns
- "Doctor can view patient history within 2 clicks."
- "System warns doctor of drug interactions before prescription save."
- "Lab results appear in patient record within 5 minutes of availability."
```

---

## 5. Detection Algorithm

### 5.1 Algorithm: `detect_domain()`

**File**: `apps/api/dda/detector.py`

```
Input: BriefInput
Output: DomainPack

Algorithm:
1. NORMALIZE text (lowercase, remove punctuation)
2. TOKENIZE into word list
3. FOR each domain in catalog:
   a. COUNT matches against strong_keywords
   b. COUNT matches against synonyms
   c. COUNT matches against standards
   d. COMPUTE score = (strong_matches * 2 + synonym_matches + standard_matches * 3) / total_keywords
4. SELECT domain with highest score
5. IF score < 0.3: return low_confidence warning
6. DETECT journey:
   a. FOR each journey in domain.journeys:
      i. COUNT verb matches in scope text
      ii. SELECT journey with most verb matches
7. BIND ontology reference from catalog
8. RETURN DomainPack with:
   - domain name
   - journey id
   - ontology_ref
   - confidence score
   - rationale string
   - evidence array (matched keywords)
   - version = 1
```

### 5.2 Scoring Formula

```
score = (strong_matches × 2 + synonym_matches × 1 + standard_matches × 3) / (total_catalog_keywords × 2)
```

| Weight | Signal Type       | Rationale                              |
|--------|-------------------|----------------------------------------|
| ×3     | Standards (HL7)   | Strong domain indicator                |
| ×2     | Strong keywords   | High correlation with domain           |
| ×1     | Synonyms          | Secondary confirmation                 |

### 5.3 Confidence Thresholds

| Confidence | Classification | Action                           |
|------------|----------------|----------------------------------|
| ≥ 0.80     | High           | Proceed normally                 |
| 0.50–0.79  | Medium         | Proceed with warning in trace    |
| 0.30–0.49  | Low            | Request domain_hint from user    |
| < 0.30     | Unknown        | Require explicit domain_hint     |

### 5.4 Pseudocode

```python
def detect_domain(brief: BriefInput) -> DomainPack:
    """
    Deterministic domain detection using rules-first approach.
    No LLM calls - pure keyword matching.
    """
    # 1. Normalize input
    text = normalize(brief.title + " " + brief.scope)
    tokens = tokenize(text)
    
    # 2. Override if domain_hint provided
    if brief.domain_hint:
        domain = catalog.get_domain(brief.domain_hint)
        if domain:
            journey = detect_journey(tokens, domain.journeys)
            return build_domain_pack(domain, journey, confidence=1.0, rationale="User hint")
    
    # 3. Score each domain
    scores = []
    for domain in catalog.domains:
        score, evidence = compute_score(tokens, domain)
        scores.append((domain, score, evidence))
    
    # 4. Select best match
    scores.sort(key=lambda x: x[1], reverse=True)
    best_domain, best_score, evidence = scores[0]
    
    # 5. Detect journey
    journey = detect_journey(tokens, best_domain.journeys)
    
    # 6. Build rationale
    rationale = f"Matched {len(evidence)} keywords: {', '.join(evidence[:5])}"
    
    return DomainPack(
        domain=best_domain.name,
        journey=journey.id,
        ontology_ref=best_domain.ontology_ref,
        confidence=best_score,
        rationale=rationale,
        evidence=evidence,
        version=1
    )
```

---

## 6. Agent Factory

### 6.1 Algorithm: `build_agent_kit()`

**File**: `apps/api/dda/factory.py`

```
Input: DomainPack
Output: AgentKit

Algorithm:
1. LOAD ontology from DomainPack.ontology_ref
2. FOR each role in ontology.roles:
   a. CREATE AgentConfig:
      - id = "agent.{role.id}"
      - role = role.name
      - persona = role.description
      - goals = derive_goals(role.capabilities)
      - guardrails = role.restrictions
      - kp_ids = lookup_kp_ids(role.id)
      - tools = []  # v1: empty
      - triggers = []  # v1: empty
      - version = 1
   b. APPEND to agents list
3. LOAD policies from ontology.constraints
4. RETURN AgentKit with:
   - domain_pack
   - agents[]
   - policies[]
   - version = 1
```

### 6.2 Hospital MVP Agents

For the hospital domain, the factory produces exactly **4 agents**:

| Agent ID        | Role    | Goals                                          |
|-----------------|---------|------------------------------------------------|
| `agent.patient` | Patient | Book appointments, view status, track bills    |
| `agent.doctor`  | Doctor  | View records, create prescriptions, order tests|
| `agent.clerk`   | Clerk   | Register patients, schedule, generate bills    |
| `agent.staff`   | Staff   | Update vitals, assist procedures, view schedule|

### 6.3 Factory Pseudocode

```python
def build_agents(domain_pack: DomainPack) -> list[AgentConfig]:
    """
    Build dynamic domain agents from ontology.
    Deterministic: same ontology → same agents.
    """
    # 1. Load ontology
    ontology = load_ontology(domain_pack.domain, version=1)
    
    # 2. Load KP index
    kp_index = load_kp_index(domain_pack.domain)
    
    agents = []
    for role in ontology.roles:
        # 3. Lookup knowledge packs for this role
        kp_ids = list_kp_ids_for_role(domain_pack.domain, role.id)
        
        # 4. Derive goals from capabilities (3-6 short bullets)
        goals = derive_goals(role.capabilities)
        
        # 5. Build agent config
        agent = AgentConfig(
            id=f"dda-{domain_pack.domain.lower()}-{role.id}",  # Semantic ID
            role=role.name,
            persona=role.description,  # 2-3 lines
            goals=goals,  # 3-6 bullets
            guardrails=role.restrictions,  # 3-6 bullets
            kp_ids=kp_ids,
            tools=["rag.search"],  # Placeholders for L3
            triggers=["after_ba_draft"],  # Basic values for orchestrator
            version=1
        )
        agents.append(agent)
    
    return agents

def prepare_agentkit(brief: BriefInput) -> AgentKit:
    """
    Full L1 preparation: detect domain + build agent kit.
    """
    domain_pack = detect_domain(brief)
    agents = build_agents(domain_pack)
    
    # Load policies from ontology
    ontology = load_ontology(domain_pack.domain, version=1)
    policies = [c.id for c in ontology.constraints]
    
    return AgentKit(
        domain_pack=domain_pack,
        agents=agents,
        policies=policies,
        routing_hints={},  # Optional metadata for L3/L4
        version=1
    )
```

---

## 7. API Endpoints

### 7.1 Router Definition

**File**: `apps/api/routers/dda.py`

| Method | Endpoint                     | Description                          | Request Body   | Response         |
|--------|------------------------------|--------------------------------------|----------------|------------------|
| POST   | `/dda/detect`                | Detect domain from brief             | `BriefInput`   | `DomainPack`     |
| GET    | `/dda/ontology/{ref}`        | Get ontology by reference            | —              | `Ontology`       |
| POST   | `/dda/prepare`               | Full DDA preparation                 | `BriefInput`   | `AgentKit`       |
| POST   | `/sessions/{id}/preview-dda` | UI preview for session               | `BriefInput`   | `AgentKit`       |

### 7.2 Endpoint Specifications

#### POST `/dda/detect`

Performs domain detection only. Lightweight endpoint for quick validation.

**Request**:
```json
{
  "title": "Hospital Management System",
  "scope": "Patients book appointments, doctors manage prescriptions",
  "constraints": [],
  "domain_hint": null
}
```

**Response (Success)**:
```json
{
  "ok": true,
  "data": {
    "domain": "Hospital Management",
    "journey": "opd",
    "ontology_ref": "hospital-v1",
    "confidence": 0.92,
    "rationale": "Strong keyword match: doctor, patient, appointment, prescription",
    "evidence": ["doctor", "patient", "appointment", "prescription"],
    "version": 1
  }
}
```

**Response (Low Confidence)**:
```json
{
  "ok": true,
  "data": {
    "domain": "Unknown",
    "journey": null,
    "ontology_ref": null,
    "confidence": 0.15,
    "rationale": "No strong domain signals detected",
    "evidence": [],
    "version": 1
  }
}
```

#### GET `/dda/ontology?domain=hospital`

Returns the full ontology for a given domain (query parameter).

**Query Parameters**:
- `domain` (required): Domain identifier (e.g., "hospital")

**Response**:
```json
{
  "ok": true,
  "data": {
    "version": 1,
    "domain": "hospital",
    "entities": [...],
    "roles": [...],
    "constraints": [...]
  }
}
```

#### POST `/dda/prepare`

Full DDA preparation: detect domain + build agent kit.

**Response**:
```json
{
  "ok": true,
  "data": {
    "domain_pack": { "...DomainPack" },
    "agents": [
      { "...AgentConfig" }
    ],
    "policies": ["clinical_billing_separation"],
    "version": 1
  }
}
```

#### POST `/sessions/{id}/preview-dda`

UI integration endpoint. Associates DDA preview with a session.

**Request**:
```json
{
  "brief_override": {
    "title": "Hospital Management System",
    "scope": "Patients book appointments",
    "constraints": []
  }
}
```

**Response (Simplified Preview)**:
```json
{
  "ok": true,
  "data": {
    "domain": "Hospital Management",
    "journey": "opd",
    "roles": ["Patient", "Doctor", "Clerk", "Staff"],
    "agent_count": 4,
    "agents": [
      {
        "id": "agent.patient",
        "role": "Patient",
        "persona": "Represents patient needs and pain points",
        "goals": ["Book appointments", "View status", "Track bills"]
      }
      // ... other agents (trimmed for preview)
    ]
  }
}
```

**Note**: This endpoint uses the session's stored brief if `brief_override` is not provided.

### 7.3 Error Responses

All errors follow the universal error envelope:

```json
{
  "ok": false,
  "error": {
    "code": "DOMAIN_NOT_FOUND",
    "message": "No domain catalog found for hint: 'xyz'",
    "details": { "hint": "xyz" }
  }
}
```

| Error Code              | HTTP Status | Description                          |
|-------------------------|-------------|--------------------------------------|
| `VALIDATION_ERROR`      | 400         | Invalid input (Pydantic validation)  |
| `DOMAIN_NOT_FOUND`      | 404         | Domain hint not in catalog           |
| `ONTOLOGY_NOT_FOUND`    | 404         | Ontology reference not found         |
| `LOW_CONFIDENCE`        | 200         | Detection confidence < 0.30 (warning)|
| `INTERNAL_ERROR`        | 500         | Unexpected server error              |

---

## 8. Folder Structure

```
apps/api/
├── dda/
│   ├── __init__.py
│   ├── detector.py          # Domain detection logic
│   ├── factory.py           # Agent factory logic
│   ├── models.py            # Pydantic models for L1
│   ├── utils.py             # YAML/MD loaders
│   ├── catalog/
│   │   ├── domain_catalog.yaml
│   │   └── hospital_journeys.yaml
│   ├── ontology/
│   │   └── hospital-v1.yaml
│   └── kp/
│       ├── kp_index.yaml
│       └── hospital/
│           ├── roles_patient.md
│           ├── roles_doctor.md
│           ├── roles_clerk.md
│           ├── roles_staff.md
│           └── policy_clinical_billing.md
├── routers/
│   ├── dda.py               # FastAPI router for /dda/*
│   └── ...
└── ...

packages/contracts/
└── src/
    ├── dda.ts               # TypeScript types (Zod)
    └── index.ts             # Re-exports
```

---

## 9. Implementation Roadmap

### Step 1 — Add Contracts (TS + Python)

**Tasks**:
- [ ] Add Zod schemas to `packages/contracts/src/dda.ts`
- [ ] Add Pydantic models to `apps/api/dda/models.py`
- [ ] Ensure version fields are present
- [ ] Ensure fixed key order (domain, journey, ontology_ref, evidence, rationale, confidence, version)
- [ ] Add Pydantic `Config` to preserve key order (or sort manually in tests)
- [ ] Export from index files

**Files**:
- `packages/contracts/src/dda.ts`
- `apps/api/dda/models.py`

**Key Order Requirements**:
- `DomainPack`: domain, journey, ontology_ref, evidence, rationale, confidence, version
- `AgentKit`: domain_pack, agents, policies, routing_hints, version

### Step 2 — Create Catalog YAML Files

**Tasks**:
- [ ] Create `apps/api/dda/catalog/` directory
- [ ] Add `domain_catalog.yaml`
- [ ] Add `hospital_journeys.yaml`
- [ ] Validate YAML syntax

**Files**:
- `apps/api/dda/catalog/domain_catalog.yaml`
- `apps/api/dda/catalog/hospital_journeys.yaml`

### Step 3 — Seed Ontology Files

**Tasks**:
- [ ] Create `apps/api/dda/ontology/` directory
- [ ] Add `hospital-v1.yaml`
- [ ] Include entities, roles, constraints

**Files**:
- `apps/api/dda/ontology/hospital-v1.yaml`

### Step 4 — Add Knowledge Packs

**Tasks**:
- [ ] Create `apps/api/dda/kp/hospital/` directory
- [ ] Add `kp_index.yaml` (or `hospital_index.yaml`)
- [ ] Add role markdown files
- [ ] Add policy markdown files

**Files**:
- `apps/api/dda/kp/kp_index.yaml` (or `apps/api/dda/kp/hospital/hospital_index.yaml`)
- `apps/api/dda/kp/hospital/roles_patient.md`
- `apps/api/dda/kp/hospital/roles_doctor.md`
- `apps/api/dda/kp/hospital/roles_clerk.md`
- `apps/api/dda/kp/hospital/roles_staff.md`
- `apps/api/dda/kp/hospital/policies_privacy.md`

### Step 4.5 — Create Utilities Module

**Tasks**:
- [ ] Create `apps/api/dda/utils.py`
- [ ] Implement `load_domain_catalog()` function
- [ ] Implement `load_hospital_journeys()` function
- [ ] Implement `load_ontology(domain, version)` function
- [ ] Implement `load_kp_text(kp_id)` function
- [ ] Implement `list_kp_ids_for_role(domain, role)` function

**File**: `apps/api/dda/utils.py`

### Step 5 — Implement Domain Detector

**Tasks**:
- [ ] Create `apps/api/dda/detector.py`
- [ ] Implement `normalize()` function
- [ ] Implement `tokenize()` function
- [ ] Implement `compute_score()` function
- [ ] Implement `detect_journey()` function
- [ ] Implement `detect_domain()` main function
- [ ] Add trace event emission

**File**: `apps/api/dda/detector.py`

### Step 6 — Implement Agent Factory

**Tasks**:
- [ ] Create `apps/api/dda/factory.py`
- [ ] Implement `load_ontology()` function
- [ ] Implement `load_kp_index()` function
- [ ] Implement `derive_goals()` function
- [ ] Implement `build_agent_kit()` main function
- [ ] Add trace event emission

**File**: `apps/api/dda/factory.py`

### Step 7 — Add FastAPI Router

**Tasks**:
- [ ] Create `apps/api/routers/dda.py`
- [ ] Implement `POST /dda/detect`
- [ ] Implement `GET /dda/ontology?domain=hospital` (query param)
- [ ] Implement `POST /dda/prepare`
- [ ] Register router in `main.py`

**File**: `apps/api/routers/dda.py`

### Step 7.5 — Session Integration

**Tasks**:
- [ ] Implement `POST /sessions/{id}/preview-dda` in sessions router or dda router
- [ ] Fetch session by session_id
- [ ] Use `brief_override` from body if present, else use `session.brief`
- [ ] Build `BriefInput` and call `prepare_agentkit()`
- [ ] Return simplified preview shape (domain, journey, roles, agent_count, agents)

**Files**:
- `apps/api/routers/sessions.py` or `apps/api/routers/dda.py`

### Step 8 — Write Unit Tests

**Tasks**:
- [ ] Test domain detection for hospital brief
- [ ] Test journey detection
- [ ] Test agent factory produces 4 agents
- [ ] Test determinism (same input → same output)
- [ ] Test low confidence handling
- [ ] Test error responses

**File**: `apps/api/tests/test_dda.py`

### Step 9 — Integrate With UI

**Tasks**:
- [ ] Add DDA preview component to L0 UI
- [ ] Call `/sessions/{id}/preview-dda` after brief submission or when opening existing session
- [ ] Display domain + journey + roles + DDA cards
- [ ] Show confidence indicator
- [ ] Keep UI simple for MVP (cards or badges)

**Files**:
- `apps/ui/src/components/DDAPreview.tsx`
- `apps/ui/src/app/run/[id]/page.tsx`

### Step 10 — Documentation & PROGRESS Update

**Tasks**:
- [ ] Update `docs/layers/L1-DDA.md` if any implementation details changed
- [ ] In `ARCHITECTURE.md`, mark L1 as Implemented (v1: rules-only)
- [ ] In `PROGRESS.md`, under L1 row:
  - Status → ✅
  - Notes → "Rules-only domain & journey detector, static ontology, 4 DDAs for hospital; Gemini integration deferred to L1.1"

---

## 10. Testing Strategy

### 10.1 Unit Tests

```python
# apps/api/tests/test_dda_detection.py

def test_hospital_brief_detects_hospital_domain():
    """Hospital brief should detect hospital domain with high confidence."""
    brief = BriefInput(
        title="Hospital Management System",
        scope="Patients book appointments, doctors manage prescriptions",
        constraints=[]
    )
    result = detect_domain(brief)
    
    assert result.domain == "Hospital Management"
    assert result.confidence >= 0.8
    assert result.journey == "opd"
    assert "patient" in result.evidence
    assert "doctor" in result.evidence

def test_hospital_brief_detects_opd_journey():
    """OPD journey detected for appointment/booking verbs."""
    brief = BriefInput(
        title="Hospital System",
        scope="book appointment, schedule visit, consult doctor",
        constraints=[]
    )
    result = detect_domain(brief)
    
    assert result.journey == "opd"

def test_domain_hint_overrides_keyword_match():
    """Explicit domain_hint should override detection."""
    brief = BriefInput(
        title="Random Title",
        scope="Random scope",
        constraints=[],
        domain_hint="hospital"
    )
    result = detect_domain(brief)
    
    assert result.domain == "Hospital Management"
    assert result.confidence == 1.0

# apps/api/tests/test_dda_agents.py

def test_hospital_agentkit_has_four_agents():
    """Hospital domain should produce exactly 4 agents."""
    domain_pack = DomainPack(
        domain="Hospital Management",
        journey="opd",
        ontology_ref="hospital-v1",
        confidence=0.92,
        rationale="Test",
        evidence=["patient", "doctor"],
        version=1
    )
    agents = build_agents(domain_pack)
    
    assert len(agents) == 4
    agent_ids = [a.id for a in agents]
    assert any("patient" in aid for aid in agent_ids)
    assert any("doctor" in aid for aid in agent_ids)
    assert any("clerk" in aid for aid in agent_ids)
    assert any("staff" in aid for aid in agent_ids)

def test_each_agent_has_persona_goals_guardrails_kp_ids():
    """Each agent must have required fields populated."""
    domain_pack = DomainPack(
        domain="Hospital Management",
        journey="opd",
        ontology_ref="hospital-v1",
        confidence=0.92,
        rationale="Test",
        evidence=["patient", "doctor"],
        version=1
    )
    agents = build_agents(domain_pack)
    
    for agent in agents:
        assert agent.persona
        assert len(agent.goals) >= 3
        assert len(agent.guardrails) >= 3
        assert len(agent.kp_ids) >= 1
        assert agent.version == 1

# apps/api/tests/test_dda_determinism.py

def test_determinism_domain_detection():
    """Same input must produce identical output for domain detection."""
    brief = BriefInput(
        title="Hospital Management",
        scope="patients book appointments with doctors",
        constraints=[]
    )
    
    result1 = detect_domain(brief)
    result2 = detect_domain(brief)
    
    assert result1.domain == result2.domain
    assert result1.confidence == result2.confidence
    assert result1.evidence == result2.evidence

def test_determinism_agentkit():
    """Same input must produce identical AgentKit (including IDs)."""
    brief = BriefInput(
        title="Hospital Management System",
        scope="Patients book appointments, doctors manage prescriptions",
        constraints=[]
    )
    
    kit1 = prepare_agentkit(brief)
    kit2 = prepare_agentkit(brief)
    
    # Serialize to JSON and compare
    import json
    json1 = json.dumps(kit1.model_dump(), sort_keys=True)
    json2 = json.dumps(kit2.model_dump(), sort_keys=True)
    
    assert json1 == json2
    assert len(kit1.agents) == len(kit2.agents)
    
    # Agent IDs must be stable
    ids1 = [a.id for a in kit1.agents]
    ids2 = [a.id for a in kit2.agents]
    assert ids1 == ids2

### 10.2 Integration Tests

```python
# apps/api/tests/test_dda_api.py

from fastapi.testclient import TestClient

@pytest.mark.asyncio
async def test_detect_endpoint():
    """POST /dda/detect returns valid DomainPack."""
    client = TestClient(app)
    response = client.post("/dda/detect", json={
        "title": "Hospital System",
        "scope": "Patients and doctors",
        "constraints": []
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert "domain" in data["data"]
    assert data["data"]["version"] == 1

@pytest.mark.asyncio
async def test_prepare_endpoint():
    """POST /dda/prepare returns valid AgentKit."""
    client = TestClient(app)
    response = client.post("/dda/prepare", json={
        "title": "Hospital System",
        "scope": "Patients book appointments",
        "constraints": []
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert "agents" in data["data"]
    assert len(data["data"]["agents"]) == 4
    assert "routing_hints" in data["data"]

@pytest.mark.asyncio
async def test_preview_dda_endpoint():
    """POST /sessions/{id}/preview-dda returns simplified preview."""
    client = TestClient(app)
    # Create a test session first
    session_response = client.post("/sessions", json={})
    session_id = session_response.json()["data"]["session_id"]
    
    response = client.post(f"/sessions/{session_id}/preview-dda", json={
        "brief_override": {
            "title": "Hospital System",
            "scope": "Patients book appointments",
            "constraints": []
        }
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert "domain" in data["data"]
    assert "roles" in data["data"]
    assert "agent_count" in data["data"]
    assert data["data"]["agent_count"] == 4
```

### 10.3 Determinism Snapshot Tests

```python
def test_snapshot_hospital_domain_pack(snapshot):
    """DomainPack output should match snapshot."""
    brief = BriefInput(
        title="Hospital Management System",
        scope="Patients book appointments, doctors prescribe medications",
        constraints=["HIPAA compliance"]
    )
    result = detect_domain(brief)
    
    # Convert to dict and remove non-deterministic fields if any
    snapshot.assert_match(result.model_dump_json(indent=2), "hospital_domain_pack.json")
```

---

## 11. Definition of Done

L1 is **complete** when all of the following are true:

### Catalogs & Data
- [ ] `domain_catalog.yaml` exists with hospital domain
- [ ] `hospital_journeys.yaml` exists with 4 journeys (opd, ipd, labs, pharmacy)
- [ ] `hospital-v1.yaml` ontology exists with 4 entities, 4 roles, 3 constraints
- [ ] Knowledge packs exist for all 4 hospital roles

### Core Logic
- [ ] `detector.py` returns stable `DomainPack` for hospital briefs
- [ ] `factory.py` returns exactly 4 agents for hospital domain
- [ ] All outputs include `version` field
- [ ] All decisions emit trace events

### API Endpoints
- [ ] `POST /dda/detect` works end-to-end
- [ ] `GET /dda/ontology/{ref}` returns ontology
- [ ] `POST /dda/prepare` returns full `AgentKit`
- [ ] `POST /sessions/{id}/preview-dda` integrates with sessions

### Testing
- [ ] Unit tests pass (detection, factory, determinism)
- [ ] Integration tests pass (API endpoints)
- [ ] Snapshot tests capture expected outputs

### Quality
- [ ] Code passes `black --check .`
- [ ] Code passes `ruff check .`
- [ ] Code passes `mypy` type checking
- [ ] All functions have docstrings

### UI Integration
- [ ] DDA preview component displays in L0 UI
- [ ] Shows domain name and confidence
- [ ] Shows 4 agent cards with roles and goals

### Acceptance Criteria
- [ ] Hospital brief → confidence ≥ 0.8
- [ ] Hospital brief → 4 DDAs with correct roles
- [ ] Same input → identical output (determinism)
- [ ] All outputs conform to RULES.md contracts

---

## 12. Future Extensions

### 12.1 LLM Fallback for Ambiguity

When rule-based detection returns low confidence (< 0.5):
- Call `cheap_model` to classify domain
- Validate against catalog to ensure known domain
- Log as trace event with `source: "llm_fallback"`

### 12.2 Embedding-Based Keyword Expansion

- Pre-compute embeddings for domain prototypes
- Cosine similarity between brief embedding and prototypes
- Combine with rule-based score: `final = (rule_score × 0.7) + (embed_score × 0.3)`

### 12.3 Multi-Domain Hybrids

Support briefs that span multiple domains:
- Example: "Hospital + Pharmacy Management"
- Return `DomainPack[]` with multiple entries
- Merge ontologies with conflict resolution

### 12.4 Auto-KP Generation

Automatically generate knowledge packs from ontology:
- Extract capabilities → generate capability descriptions
- Extract constraints → generate restriction rules
- Use `cheap_model` for initial generation, human review for v1

### 12.5 Additional Domains

Planned domain expansions:
- Banking / Financial Services
- Learning Management System (LMS)
- E-commerce / Retail
- Hotel / Hospitality
- Sports Booking

Each requires:
- Domain catalog entry
- Journey definitions
- Ontology file
- Knowledge packs
- Unit tests

---

## Appendix A: Contract Schemas (TypeScript)

```typescript
// packages/contracts/src/dda.ts
import { z } from "zod";

// Input
export const BriefInputSchema = z.object({
  title: z.string().min(3),
  scope: z.string().min(10),
  constraints: z.array(z.string()).optional().default([]),
  domain_hint: z.string().nullable().optional(),
});
export type BriefInput = z.infer<typeof BriefInputSchema>;

// DomainPack
export const DomainPackSchema = z.object({
  domain: z.string(),
  journey: z.string().nullable(),
  ontology_ref: z.string().nullable(),
  confidence: z.number().min(0).max(1),
  rationale: z.string(),
  evidence: z.array(z.string()),
  version: z.number().int().positive(),
});
export type DomainPack = z.infer<typeof DomainPackSchema>;

// AgentConfig
export const AgentConfigSchema = z.object({
  id: z.string(),
  role: z.string(),
  persona: z.string(),
  goals: z.array(z.string()),
  guardrails: z.array(z.string()),
  kp_ids: z.array(z.string()),
  tools: z.array(z.string()),
  triggers: z.array(z.string()),
  version: z.number().int().positive(),
});
export type AgentConfig = z.infer<typeof AgentConfigSchema>;

// AgentKit
export const AgentKitSchema = z.object({
  domain_pack: DomainPackSchema,
  agents: z.array(AgentConfigSchema),
  policies: z.array(z.string()),
  routing_hints: z.record(z.unknown()).optional().default({}),
  version: z.number().int().positive(),
});
export type AgentKit = z.infer<typeof AgentKitSchema>;
```

---

## Appendix B: Pydantic Models (Python)

```python
# apps/api/dda/models.py
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional

class BriefInput(BaseModel):
    title: str = Field(..., min_length=3)
    scope: str = Field(..., min_length=10)
    constraints: list[str] = Field(default_factory=list)
    domain_hint: Optional[str] = None

class DomainPack(BaseModel):
    model_config = ConfigDict(
        # Preserve field order for deterministic JSON serialization
        # Or use json_encoders and manual sorting in tests
    )
    
    domain: str
    journey: Optional[str]
    ontology_ref: Optional[str]
    evidence: list[str]  # Fixed order: domain, journey, ontology_ref, evidence, rationale, confidence, version
    rationale: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    version: int = Field(..., ge=1)

class AgentConfig(BaseModel):
    id: str
    role: str
    persona: str
    goals: list[str]
    guardrails: list[str]
    kp_ids: list[str]
    tools: list[str] = Field(default_factory=list)
    triggers: list[str] = Field(default_factory=list)
    version: int = Field(..., ge=1)

class AgentKit(BaseModel):
    model_config = ConfigDict(
        # Preserve field order: domain_pack, agents, policies, routing_hints, version
    )
    
    domain_pack: DomainPack
    agents: list[AgentConfig]
    policies: list[str]
    routing_hints: dict = Field(default_factory=dict)  # Optional metadata for L3/L4
    version: int = Field(..., ge=1)
```

---

## Appendix C: Trace Event Examples

```json
{
  "event_id": "evt-001",
  "session_id": "sess-abc123",
  "run_id": "run-xyz789",
  "agent": "DDA.Detector",
  "type": "domain_detected",
  "timestamp": "2025-12-06T10:30:00Z",
  "payload": {
    "domain": "Hospital Management",
    "confidence": 0.92,
    "evidence_count": 4
  }
}
```

```json
{
  "event_id": "evt-002",
  "session_id": "sess-abc123",
  "run_id": "run-xyz789",
  "agent": "DDA.Factory",
  "type": "agents_created",
  "timestamp": "2025-12-06T10:30:01Z",
  "payload": {
    "agent_count": 4,
    "agent_ids": ["agent.patient", "agent.doctor", "agent.clerk", "agent.staff"]
  }
}
```

---

*Document Version: 1.0*  
*Last Updated: 2025-12-06*  
*Author: AIMARES Development Team*

