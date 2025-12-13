# API Specification

> **AIMARES – HTTP API Specification (FastAPI Backend)**

This document defines the HTTP API for the AI-Assisted Multi-Agent Requirements Engineering System (AIMARES).

The API is designed to be:

- **Deterministic** – same inputs → same outputs
- **JSON-only** – all responses (including errors) are JSON
- **Traceable** – every run emits trace events
- **Stable & versioned** – core resources have `id`, `version`, `checksum`

---

## Table of Contents

1. [General Conventions](#1-general-conventions)
2. [Standard Response & Error Format](#2-standard-response--error-format)
3. [Core Resources](#3-core-resources)
4. [Endpoints](#4-endpoints)
5. [Status Codes Summary](#5-status-codes-summary)
6. [Implementation Notes](#6-implementation-notes)

---

## 1. General Conventions

### Base URL

```
http://localhost:8000/api/v1
```

### Content Type

All requests and responses use:

```
Content-Type: application/json
```

### Authentication

For FYP phase: simple no-auth or later:

```
Authorization: Bearer <token>
```

(If you add JWT) — This spec keeps auth optional/extendable.

### ID Format

All IDs are **UUIDv4** strings, e.g.:

```
"f1e8c21b-2321-4b57-9a7b-8f13697cea1d"
```

### Model Provider Selection

All LLM-powered endpoints support optional model configuration:

| Field         | Type    | Default            | Description                    |
|---------------|---------|--------------------|---------------------------------|
| `provider`    | string  | `"gemini"`         | LLM provider (`gemini`, `openai`, `deepseek`) |
| `model_id`    | string  | `"gemini-2.0-flash"` | Specific model to use        |
| `temperature` | number  | `0.0`              | Output randomness (0.0–0.2 for determinism) |
| `seed`        | integer | `42`               | Random seed for reproducibility |

If omitted, the server uses central defaults from config.

---

## 2. Standard Response & Error Format

> **Implementation Note**: This spec shows two response styles. For implementation, use the **simplified `ok` envelope** from Section 7 as the canonical format. The verbose `success + data + meta` format below is for reference only.

### 2.1 Canonical Response Format (Use This)

```json
{
  "ok": true,
  "session_id": "uuid",
  "status": "idle"
}
```

**Error:**
```json
{
  "ok": false,
  "error": {
    "code": "RUN_NOT_FOUND",
    "message": "Run with id '...' was not found.",
    "details": {}
  }
}
```

### 2.2 Verbose Format (Reference Only)

Some examples in this doc use a more verbose format with `meta`:

```json
{
  "success": true,
  "data": { ... },
  "meta": {
    "request_id": "req-uuid",
    "timestamp": "2025-12-04T21:15:00Z"
  }
}
```

| Field  | Description                          |
|--------|--------------------------------------|
| `data` | Payload (object or array)            |
| `meta` | Metadata useful for logging/debugging|

> When implementing, prefer the simpler `ok` format. Add `meta` only if you need request tracing in production.

### Common Error Codes

| Code                | Description                        |
|---------------------|------------------------------------|
| `VALIDATION_ERROR`  | Invalid request payload            |
| `SESSION_NOT_FOUND` | Session ID doesn't exist           |
| `RUN_NOT_FOUND`     | Run ID doesn't exist               |
| `RUN_NOT_READY`     | Run hasn't completed yet           |
| `INTERNAL_ERROR`    | Server-side error                  |
| `ORCHESTRATOR_ERROR`| Pipeline/agent failure             |

---

## 3. Core Resources

### Session

Represents a logical context (e.g., one project/system being analyzed).

```json
{
  "session_id": "uuid",
  "title": "Hospital Management System",
  "brief": "We want a hospital management system ...",
  "created_at": "2025-12-04T21:00:00Z",
  "updated_at": "2025-12-04T21:00:00Z",
  "metadata": {
    "domain_hint": "Hospital",
    "created_by": "student-ali"
  }
}
```

### Run

Represents one pipeline execution (L3 multi-agent run) under a session.

```json
{
  "run_id": "uuid",
  "session_id": "uuid",
  "status": "completed",
  "created_at": "2025-12-04T21:02:00Z",
  "updated_at": "2025-12-04T21:05:30Z",
  "config": {
    "provider": "gemini",
    "model_id": "gemini-2.0-flash",
    "temperature": 0.0,
    "top_p": 0.3,
    "seed": 42
  },
  "summary": "Generated SRS bundle for Hospital Management System."
}
```

**Allowed `status` values:**

| Status      | Description                    |
|-------------|--------------------------------|
| `pending`   | Run created, waiting to start  |
| `running`   | Pipeline is executing          |
| `completed` | Successfully finished          |
| `failed`    | Error occurred during execution|

### TraceEvent

```json
{
  "event_id": "uuid",
  "session_id": "uuid",
  "run_id": "uuid",
  "agent": "BusinessAnalyst",
  "type": "stories_generated",
  "timestamp": "2025-12-04T21:03:10Z",
  "payload": {
    "story_count": 12
  }
}
```

### SRSBundle (Summary)

Full SRS bundle is large; summary is returned in list views:

```json
{
  "bundle_id": "uuid",
  "version": 1,
  "checksum": "sha256-hex-string",
  "domain": "Hospital Management",
  "stats": {
    "story_count": 24,
    "nfr_count": 10,
    "api_count": 8,
    "ui_screen_count": 6
  }
}
```

---

## 4. Endpoints

### 4.1 Health Check

```
GET /health
```

**Purpose:** Quick check if the API is up.

**Response Example:**

```json
{
  "success": true,
  "data": {
    "status": "ok",
    "version": "1.0.0",
    "timestamp": "2025-12-04T21:00:00Z"
  },
  "meta": {
    "request_id": "req-uuid",
    "timestamp": "2025-12-04T21:00:00Z"
  }
}
```

---

### 4.2 Create Session

```
POST /sessions
```

**Purpose:** Start a new session for a system/project.

**Request Body:**

```json
{
  "title": "Hospital Management System",
  "brief": "We want a hospital management system that supports appointments, billing...",
  "metadata": {
    "domain_hint": "Hospital",
    "course": "FYP",
    "semester": "Fall-2025"
  }
}
```

| Field      | Required | Description                              |
|------------|----------|------------------------------------------|
| `title`    | Yes      | Short name for the system                |
| `brief`    | Yes      | Initial system description               |
| `metadata` | No       | Optional extra info                      |

**Response (201 Created):**

```json
{
  "success": true,
  "data": {
    "session_id": "uuid",
    "title": "Hospital Management System",
    "brief": "We want a hospital management system that supports appointments, billing...",
    "created_at": "2025-12-04T21:01:00Z",
    "updated_at": "2025-12-04T21:01:00Z",
    "metadata": {
      "domain_hint": "Hospital",
      "course": "FYP",
      "semester": "Fall-2025"
    }
  },
  "meta": {
    "request_id": "req-uuid",
    "timestamp": "2025-12-04T21:01:00Z"
  }
}
```

---

### 4.3 Get Session

```
GET /sessions/{session_id}
```

**Purpose:** Retrieve one session, including its current runs summary.

**Response Example:**

```json
{
  "success": true,
  "data": {
    "session": {
      "session_id": "uuid",
      "title": "Hospital Management System",
      "brief": "We want a hospital management system...",
      "created_at": "2025-12-04T21:01:00Z",
      "updated_at": "2025-12-04T21:05:30Z",
      "metadata": {
        "domain_hint": "Hospital"
      }
    },
    "runs": [
      {
        "run_id": "uuid",
        "status": "completed",
        "created_at": "2025-12-04T21:02:00Z",
        "updated_at": "2025-12-04T21:05:30Z",
        "config": {
          "provider": "gemini",
          "model_id": "gemini-2.0-flash",
          "temperature": 0.0,
          "seed": 42
        },
        "summary": "Generated SRS v1 for initial brief."
      }
    ]
  },
  "meta": {
    "request_id": "req-uuid",
    "timestamp": "2025-12-04T21:06:00Z"
  }
}
```

---

### 4.4 Preview Domain & DDAs

```
POST /sessions/{session_id}/preview-dda
```

**Purpose:** Show domain understanding + dynamic domain agents (DDAs) for a given brief without running full pipeline. Useful for UI preview.

**Request Body:**

```json
{
  "brief_override": "optional brief text; if omitted, session.brief is used"
}
```

**Response Example:**

```json
{
  "success": true,
  "data": {
    "domain": "Hospital Management",
    "roles": ["Patient", "Doctor", "Receptionist", "Admin"],
    "ddas": [
      {
        "agent_id": "uuid",
        "role": "Patient",
        "persona": "Individual seeking medical services and appointments",
        "capabilities": [
          "book_appointment",
          "view_prescription",
          "view_billing"
        ],
        "constraints": [
          "cannot_modify_clinical_notes"
        ],
        "version": 1
      }
    ]
  },
  "meta": {
    "request_id": "req-uuid",
    "timestamp": "2025-12-04T21:02:30Z"
  }
}
```

---

### 4.4a DDA Endpoints (L1 — Domain-Driven Agent Layer)

These endpoints provide direct access to L1 domain detection and agent preparation.

#### POST `/dda/detect`

**Purpose:** Detect domain and journey from a brief (rules-first, no LLM in v1).

**Request Body:**

```json
{
  "title": "Hospital Management System",
  "scope": "Patients book appointments with doctors and receive lab test reports and bills.",
  "constraints": ["HIPAA compliance", "audit logging"],
  "domain_hint": null
}
```

| Field         | Required | Description                              |
|---------------|----------|------------------------------------------|
| `title`       | Yes      | System name (min 3 chars)                |
| `scope`       | Yes      | Functionality description (min 10 chars) |
| `constraints` | No       | NFR hints                                |
| `domain_hint` | No       | Optional domain override (e.g., "hospital") |

**Response (200 OK):**

```json
{
  "ok": true,
  "data": {
    "domain": "Hospital Management",
    "journey": "opd",
    "ontology_ref": "hospital-v1",
    "confidence": 0.45,
    "rationale": "Domain selected based on keyword matches: patient, doctor, appointment, lab, billing with score=0.45.",
    "evidence": ["patient", "doctor", "appointment", "lab", "billing"],
    "version": 1
  },
  "error": null
}
```

---

#### POST `/dda/prepare`

**Purpose:** Full L1 pipeline — detect domain + build agent kit with DDAs.

**Request Body:** Same as `/dda/detect`.

**Response (200 OK):**

```json
{
  "ok": true,
  "data": {
    "domain_pack": {
      "domain": "Hospital Management",
      "journey": "opd",
      "ontology_ref": "hospital-v1",
      "confidence": 0.45,
      "rationale": "Domain selected based on keyword matches...",
      "evidence": ["patient", "doctor", "appointment"],
      "version": 1
    },
    "agents": [
      {
        "id": "dda:hospital:patient:v1",
        "role": "Patient",
        "persona": "Represents a patient using the hospital system...",
        "goals": ["Book appointments", "View prescriptions", "Track bills"],
        "guardrails": ["Cannot modify clinical notes", "Cannot override payments"],
        "kp_ids": ["kp:hospital:roles:patient"],
        "tools": ["rag.search", "validate.requirements"],
        "triggers": ["after_domain_detection", "before_ba_stories"],
        "version": 1
      },
      {
        "id": "dda:hospital:doctor:v1",
        "role": "Doctor",
        "persona": "Represents a doctor who diagnoses patients...",
        "goals": ["View patient history", "Record diagnoses", "Order tests"],
        "guardrails": ["Cannot modify billing records"],
        "kp_ids": ["kp:hospital:roles:doctor"],
        "tools": ["rag.search", "validate.requirements"],
        "triggers": ["after_ba_stories", "during_srs_refinement"],
        "version": 1
      }
    ],
    "policies": [
      "Respect patient privacy and confidentiality.",
      "Separate clinical responsibilities from billing responsibilities.",
      "Apply least-privilege access to all patient data."
    ],
    "routing_hints": {},
    "version": 1
  },
  "error": null
}
```

---

#### GET `/dda/ontology`

**Purpose:** Get ontology for a given domain.

**Query Parameters:**

| Param    | Required | Description                |
|----------|----------|----------------------------|
| `domain` | Yes      | Domain ID (e.g., "hospital") |

**Request Example:**

```
GET /dda/ontology?domain=hospital
```

**Response (200 OK):**

```json
{
  "ok": true,
  "data": {
    "version": 1,
    "domain": "hospital",
    "id": "hospital-v1",
    "entities": [
      { "id": "patient", "name": "Patient", "attributes": ["mrn", "name", "date_of_birth"] },
      { "id": "appointment", "name": "Appointment", "attributes": ["datetime", "doctor_id", "patient_id"] }
    ],
    "roles": [
      { "id": "patient", "label": "Patient", "description": "End user receiving care..." },
      { "id": "doctor", "label": "Doctor", "description": "Clinical user responsible for diagnosis..." }
    ],
    "constraints": [
      { "id": "clinical_billing_separation", "description": "Clinical actors cannot modify billing records." }
    ]
  },
  "error": null
}
```

---

### 4.5 Start Run (Main RE Pipeline)

```
POST /crew/run/{session_id}
```

**Purpose:** Start a new deterministic L3 run for a given session.

**Note:** In the current MVP implementation, `session_id` serves as both the session and run identifier.

**Request Body:**

```json
{
  "title": "Hospital Management System",
  "scope": "Patients book appointments with doctors...",
  "constraints": ["HIPAA compliance", "audit logging"],
  "domain_hint": "hospital",
  "options": {
    "target_stack": "web_rest",
    "include_nfr": true,
    "include_apis": true,
    "include_ui": true
  },
  "model_config": {
    "provider": "gemini",
    "model_id": "gemini-2.0-flash",
    "temperature": 0.0,
    "seed": 42
  }
}
```

| Field           | Required | Description                              |
|-----------------|----------|------------------------------------------|
| `title`         | Yes      | Brief title                              |
| `scope`         | Yes      | Brief scope description                  |
| `constraints`   | No       | List of constraints                      |
| `domain_hint`   | No       | Domain hint for detection                |
| `options`       | No       | Pipeline options (NFR, APIs, UI)         |
| `model_config`  | No       | LLM settings (uses defaults if omitted)  |

**Model Config Fields:**

| Field         | Default              | Description                    |
|---------------|----------------------|--------------------------------|
| `provider`    | `"gemini"`           | `"gemini"`, `"openai"`, `"deepseek"` |
| `model_id`    | `"gemini-2.0-flash"` | Provider-specific model ID     |
| `temperature` | `0.0`                | 0.0–0.2 for deterministic runs |
| `seed`        | `42`                 | Random seed for reproducibility|

**Response (202 Accepted):**

```json
{
  "success": true,
  "data": {
    "run_id": "uuid",
    "session_id": "uuid",
    "status": "pending",
    "created_at": "2025-12-04T21:03:00Z",
    "updated_at": "2025-12-04T21:03:00Z",
    "config": {
      "provider": "gemini",
      "model_id": "gemini-2.0-flash",
      "temperature": 0.0,
      "top_p": 0.3,
      "seed": 42
    },
    "summary": "Run created, waiting in orchestrator queue."
  },
  "meta": {
    "request_id": "req-uuid",
    "timestamp": "2025-12-04T21:03:00Z"
  }
}
```

#### Determinism Guarantee

When using the same `(session_id, brief, provider, model_id, seed, temperature)`:
- **Same input → Same output**
- Trace events will be identical
- SRS bundle checksum will match

> **Note:** The actual processing is handled asynchronously by the orchestrator. For FYP, you can run it synchronously and update status as you go.

---

### 4.6 Get Run Status & Summary

```
GET /sessions/{session_id}
```

**Purpose:** Get session with run status and SRS bundle summary when available.

**Response (while running):**

```json
{
  "success": true,
  "data": {
    "run": {
      "run_id": "uuid",
      "session_id": "uuid",
      "status": "running",
      "created_at": "2025-12-04T21:03:00Z",
      "updated_at": "2025-12-04T21:04:10Z",
      "config": {
        "provider": "gemini",
        "model_id": "gemini-2.0-flash",
        "temperature": 0.0,
        "seed": 42
      },
      "summary": "Pipeline is currently at 'LeadDeveloperAgent'."
    },
    "bundle_summary": null
  },
  "meta": {
    "request_id": "req-uuid",
    "timestamp": "2025-12-04T21:04:10Z"
  }
}
```

**Response (when completed):**

```json
{
  "success": true,
  "data": {
    "run": {
      "run_id": "uuid",
      "session_id": "uuid",
      "status": "completed",
      "created_at": "2025-12-04T21:03:00Z",
      "updated_at": "2025-12-04T21:05:30Z",
      "config": {
        "provider": "gemini",
        "model_id": "gemini-2.0-flash",
        "temperature": 0.0,
        "seed": 42
      },
      "summary": "Generated SRS bundle (v1)."
    },
    "bundle_summary": {
      "bundle_id": "uuid",
      "version": 1,
      "checksum": "sha256-hex-string",
      "domain": "Hospital Management",
      "stats": {
        "story_count": 24,
        "nfr_count": 10,
        "api_count": 8,
        "ui_screen_count": 6
      }
    }
  },
  "meta": {
    "request_id": "req-uuid",
    "timestamp": "2025-12-04T21:05:30Z"
  }
}
```

---

### 4.7 Get Full SRS Bundle (Artifacts)

```
GET /runs/{run_id}/artifacts
```

**Purpose:** Fetch the full SRS bundle JSON produced by the pipeline.

**Bundle Contains (v1 Contracts):**
- `stories[]` — Story objects
- `nfrs[]` — NFR objects
- `apis[]` — API objects
- `quality` — QualityReport
- `gaps` — GapReport
- `traceability[]` — Links between artifacts

**Response Example:**

```json
{
  "success": true,
  "data": {
    "bundle": {
      "bundle_id": "uuid",
      "version": 1,
      "checksum": "sha256-hex-string",
      "domain": "Hospital Management",
      "stories": [
        {
          "id": "story-001",
          "journey": "registration",
          "persona": "patient",
          "title": "Patient uploads medical documents during registration",
          "story": "As a patient, I want to upload my medical documents...",
          "objective": "Enable patients to attach documents at registration.",
          "flow": [
            "Patient opens registration form.",
            "Patient clicks 'Upload documents'.",
            "System validates file type and size.",
            "Patient submits the form."
          ],
          "ac": [
            "Patient can upload at least one document.",
            "Allowed file types: pdf, jpg, png.",
            "Maximum file size: 5 MB."
          ],
          "tags": ["registration", "upload"],
          "links": { "api_ids": ["api-001"], "nfr_ids": ["nfr-001"] },
          "linked_nfr_ids": ["nfr-001", "nfr-002"]
        }
      ],
      "nfrs": [
        {
          "id": "nfr-001",
          "category": "performance",
          "text": "95% of uploads complete within 3 seconds.",
          "metric": "p95_upload_time_ms <= 3000"
        }
      ],
      "apis": [
        {
          "method": "POST",
          "path": "/api/v1/patients/{patient_id}/documents",
          "req_schema": { "type": "object", "properties": { "files": { "type": "array" } } },
          "res_schema": { "type": "object", "properties": { "ok": { "type": "boolean" } } },
          "latency_p95_ms": 2500,
          "auth": { "required": true, "scheme": "BearerJWT" }
        }
      ],
      "ui_screens": [
        {
          "id": "ui-001",
          "name": "Document Upload Screen",
          "description": "Patient uploads medical documents",
          "linked_stories": ["story-001"]
        }
      ],
      "quality": {
        "scores": {
          "invest": 0.87,
          "ambiguity": 0.92,
          "consistency": 0.9,
          "nfr_coverage": 0.78
        },
        "global": "Stories mostly meet INVEST criteria.",
        "recommendations": [
          "Clarify error messages in story-001 acceptance criteria."
        ]
      },
      "gaps": {
        "new_stories": [],
        "duplicates_merged": [],
        "coverage": {
          "journeys": { "registration": { "expected": 5, "actual": 4 } },
          "personas": { "patient": { "covered": true } }
        }
      },
      "traceability": [
        {
          "story_id": "story-001",
          "nfr_ids": ["nfr-001", "nfr-002"],
          "api_ids": ["api-001"],
          "ui_ids": ["ui-001"]
        }
      ]
    }
  },
  "meta": {
    "request_id": "req-uuid",
    "timestamp": "2025-12-04T21:05:40Z"
  }
}
```

**If run is not yet completed:**

Return `400` with `error.code = "RUN_NOT_READY"`.

---

### 4.8 Get Trace Events (Polling)

```
GET /trace/{session_id}
```

**Purpose:** Retrieve trace events for a session (for simple polling).

**Query Params:**

| Param             | Required | Description                          |
|-------------------|----------|--------------------------------------|
| `after_timestamp` | No       | ISO-8601 string – return events after this time |
| `limit`           | No       | Max events (default: 100)            |

**Response Example:**

```json
{
  "success": true,
  "data": {
    "events": [
      {
        "event_id": "uuid",
        "session_id": "uuid",
        "run_id": "uuid",
        "agent": "SystemAnalyst",
        "type": "context_pack_built",
        "timestamp": "2025-12-04T21:03:15Z",
        "payload": {
          "chunks_used": 12
        }
      },
      {
        "event_id": "uuid",
        "session_id": "uuid",
        "run_id": "uuid",
        "agent": "BusinessAnalyst",
        "type": "stories_generated",
        "timestamp": "2025-12-04T21:03:45Z",
        "payload": {
          "story_count": 18
        }
      }
    ]
  },
  "meta": {
    "request_id": "req-uuid",
    "timestamp": "2025-12-04T21:03:50Z"
  }
}
```

---

### 4.9 Live Trace Streaming (SSE)

```
GET /trace/{session_id}/stream
```

**Content-Type:** `text/event-stream`

**Purpose:** Real-time trace events via Server-Sent Events for the Live Trace Viewer.

**TraceEvent Format (v1 Contract):**

```json
{
  "ts": "2025-12-04T19:10:23.456Z",
  "from": "BusinessAnalyst",
  "act": "story-refinement",
  "summary": "Refined initial upload story and linked performance/security NFRs.",
  "refs": [
    { "type": "story", "id": "story-001" },
    { "type": "nfr", "id": "nfr-upload-performance" }
  ]
}
```

**SSE Stream Format:**

```
data: {"ts": "2025-12-04T19:10:20.000Z", "from": "SystemAnalyst", "act": "context-pack-built", "summary": "Retrieved 12 relevant chunks from RAG.", "refs": []}

data: {"ts": "2025-12-04T19:10:23.456Z", "from": "BusinessAnalyst", "act": "story-refinement", "summary": "Refined upload story.", "refs": [{"type": "story", "id": "story-001"}]}

data: {"ts": "2025-12-04T19:10:30.000Z", "from": "Validator", "act": "quality-check", "summary": "INVEST score: 0.87", "refs": []}
```

Each `data:` line contains a serialized `TraceEvent` JSON.

The Next.js frontend subscribes and updates the "Live Trace Viewer" component.

---

### 4.10 Get Supported Models

```
GET /models
```

**Purpose:** List supported model providers and their available models.

**Response Example:**

```json
{
  "success": true,
  "data": {
    "default_provider": "gemini",
    "default_model_id": "gemini-2.0-flash",
    "default_temperature": 0.0,
    "default_seed": 42,
    "providers": {
      "gemini": {
        "status": "active",
        "models": [
          {
            "model_id": "gemini-2.0-flash",
            "description": "Fast, efficient model for most tasks",
            "default": true
          },
          {
            "model_id": "gemini-1.5-pro",
            "description": "More capable model for complex tasks",
            "default": false
          }
        ]
      },
      "openai": {
        "status": "future",
        "models": [
          {
            "model_id": "gpt-4.1-mini",
            "description": "Cost-effective GPT-4 variant",
            "default": true
          }
        ]
      },
      "deepseek": {
        "status": "future",
        "models": [
          {
            "model_id": "deepseek-chat",
            "description": "General chat model",
            "default": true
          },
          {
            "model_id": "deepseek-reasoner",
            "description": "Enhanced reasoning capabilities",
            "default": false
          }
        ]
      }
    }
  },
  "meta": {
    "request_id": "req-uuid",
    "timestamp": "2025-12-04T21:00:00Z"
  }
}
```

> **Note:** For FYP, only `gemini` provider is actively implemented. Other providers are listed for architectural completeness and future extensibility.

---

## 5. Status Codes Summary

| Code | Meaning                                        |
|------|------------------------------------------------|
| 200  | OK – normal successful response                |
| 201  | Created – new resource created (session)       |
| 202  | Accepted – run accepted/started                |
| 400  | Bad Request – invalid input / run not ready    |
| 404  | Not Found – session/run doesn't exist          |
| 500  | Internal Server Error – server-side / orchestrator crash |

---

## 6. Implementation Notes

### Pydantic Models

Back this spec with Pydantic models:

- `Session`
- `Run`
- `RunConfig` (provider, model_id, temperature, seed)
- `SRSBundle`
- `Story`
- `NFR`
- `APIContract`
- `UIScreen`
- `TraceEvent`

All of them must include:
- Stable IDs (UUIDs)
- Where relevant: `version`, `checksum`

### Model Client Abstraction

The API uses a provider-agnostic `ModelClient`:

```python
# Selection logic
def get_model_client(provider: str = None, model_id: str = None):
    provider = provider or config.PROVIDER_DEFAULT  # "gemini"
    model_id = model_id or config.MODEL_DEFAULT     # "gemini-2.0-flash"
    return PROVIDERS[provider](model_id)
```

### Determinism Rules

| Setting       | Default | Purpose                          |
|---------------|---------|----------------------------------|
| `temperature` | `0.0`   | Eliminate randomness in output   |
| `seed`        | `42`    | Reproducible random operations   |
| `json_mode`   | `true`  | Force structured JSON responses  |
| `top_p`       | `0.3`   | Limit sampling diversity         |

**Guarantee**: Same `(prompt, provider, model_id, seed, temperature)` = Same output.

### Example: Run with Custom Provider (Future)

```bash
# Using OpenAI instead of Gemini (future feature)
curl -X POST /api/v1/crew/run/{session_id} \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Hospital Management System",
    "scope": "Patients book appointments...",
    "model_config": {
      "provider": "openai",
      "model_id": "gpt-4.1-mini",
      "temperature": 0.0,
      "seed": 42
    }
  }'
```

### Endpoint Quick Reference (Actual Implementation)

| Method | Endpoint                              | Purpose                    | Status |
|--------|---------------------------------------|----------------------------|--------|
| GET    | `/health`                             | Health check               | ✅     |
| POST   | `/sessions`                           | Create session             | ✅     |
| GET    | `/sessions/{session_id}`              | Get session                | ✅     |
| POST   | `/sessions/{session_id}/preview-dda`  | Preview domain & DDAs      | ✅ L1  |
| POST   | `/dda/detect`                         | Detect domain from brief   | ✅ L1  |
| POST   | `/dda/prepare`                        | Full L1 pipeline → AgentKit| ✅ L1  |
| GET    | `/dda/ontology`                       | Get domain ontology        | ✅ L1  |
| POST   | `/crew/run/{session_id}`              | Start pipeline run         | ✅ L3  |
| GET    | `/trace/{session_id}/stream`          | Live trace (SSE)           | ✅     |
| GET    | `/download/{session_id}`              | Get bundle download links  | ✅     |
| POST   | `/rag/search`                         | Semantic search            | ✅ L2  |
| GET    | `/rag/ready`                          | RAG health check           | ✅ L2  |
| GET    | `/rag/glossary/{domain}`              | Get domain glossary        | ✅ L2  |

---

## 7. Simplified Response Contracts

### Session Creation Response

```json
{
  "ok": true,
  "session_id": "uuid",
  "status": "idle"
}
```

### Run Start Response

```json
{
  "ok": true,
  "run_id": "uuid",
  "status": "started"
}
```

### Run Completion Response (Full Output)

```json
{
  "ok": true,
  "stories": [
    {
      "id": "story-001",
      "journey": "registration",
      "persona": "patient",
      "title": "Patient uploads documents",
      "story": "As a patient, I want to...",
      "objective": "Enable document upload",
      "flow": ["Step 1", "Step 2"],
      "ac": ["AC 1", "AC 2"],
      "tags": ["registration"],
      "links": {},
      "linked_nfr_ids": ["nfr-001"]
    }
  ],
  "nfrs": [
    {
      "id": "nfr-001",
      "category": "performance",
      "text": "95% uploads < 3s",
      "metric": "p95_upload_ms <= 3000"
    }
  ],
  "apis": [
    {
      "method": "POST",
      "path": "/api/v1/documents",
      "req_schema": {},
      "res_schema": {},
      "latency_p95_ms": 2500
    }
  ],
  "quality_report": {
    "scores": { "invest": 0.87, "ambiguity": 0.92 },
    "global": "Stories meet INVEST criteria.",
    "recommendations": []
  },
  "gap_report": {
    "new_stories": [],
    "duplicates_merged": [],
    "coverage": {}
  },
  "trace": [
    {
      "ts": "2025-12-04T19:10:23.456Z",
      "from": "BusinessAnalyst",
      "act": "story-refinement",
      "summary": "Refined stories",
      "refs": []
    }
  ]
}
```

### Download Bundle Response

```json
{
  "ok": true,
  "links": {
    "stories": "https://storage.example.com/session-123/stories.md",
    "nfrs": "https://storage.example.com/session-123/nfrs.json",
    "apis": "https://storage.example.com/session-123/apis.json",
    "quality": "https://storage.example.com/session-123/quality.json",
    "matrix": "https://storage.example.com/session-123/traceability.csv",
    "trace": "https://storage.example.com/session-123/trace.jsonl",
    "zip": "https://storage.example.com/session-123/bundle.zip"
  }
}
```

### Universal Error Response

```json
{
  "ok": false,
  "error": {
    "code": "INVALID_INPUT",
    "message": "Brief text is required and must be at least 20 characters.",
    "details": {
      "field": "brief",
      "received_length": 5,
      "min_length": 20
    }
  }
}
```

**Standard Error Codes:**

| Code | Description |
|------|-------------|
| `VALIDATION_ERROR` | Request payload validation failed |
| `SESSION_NOT_FOUND` | Session ID doesn't exist |
| `RUN_NOT_FOUND` | Run ID doesn't exist |
| `RUN_NOT_READY` | Run hasn't completed yet |
| `RUN_FAILED` | Pipeline execution failed |
| `INVALID_INPUT` | General input validation error |
| `ORCHESTRATOR_ERROR` | Agent pipeline failure |
| `MODEL_ERROR` | LLM provider error |
| `INTERNAL_ERROR` | Unexpected server error |

