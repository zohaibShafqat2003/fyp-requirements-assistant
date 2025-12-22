# L5 — Artifact Composer Implementation Guide

**Purpose:** Convert the pipeline outputs (ContextPack, StorySet, QualityReport, GapReport, DomainPack) into finalized, deterministic engineering artifacts:

- SRS (IEEE-830 / ISO-29148 structure)
- Stories (JSON + Markdown)
- Traceability Matrix (CSV)
- API Specification (Markdown)
- Bundle Manifest + ZIP Packaging

This layer sits after L4 in the Orchestrator pipeline and represents the final deliverable generation stage for AIMARES.

## 1. Objectives & Requirements

### 🎯 Primary Goals

- Produce professional, structured documents that a real SDLC team can use.
- Ensure determinism — same input must generate same artifacts.
- Provide artifacts through the existing `/download/{run_id}/info` API.
- Integrate seamlessly with the pipeline and UI (L0).

### 📌 Artifacts Produced

| Artifact | Format | Description |
|----------|--------|-------------|
| SRS Document | Markdown (srs.md) | Requirements document with IEEE-830/ISO-29148 sections |
| User Stories Export | JSON (stories.json), Markdown (stories.md) | Canonical story formats for developers |
| Traceability Matrix | CSV (traceability.csv) | Link Stories ↔ Personas ↔ Journeys ↔ NFR Categories ↔ AC |
| API Specification | Markdown (api_spec.md) | Lightweight API modeling from accepted stories |
| Quality Report | JSON (quality.json) | L4 quality metrics and validation results |
| Trace Log | JSON Lines (trace.jsonl) | Complete pipeline execution trace (1 event per line) |
| Bundle Manifest | JSON (manifest.json) | Summary metadata, sizes, and file hashes |
| ZIP Bundle | bundle.zip | Packed collection of all artifacts for download |

## 2. Directory Structure

Add a new subsystem:

```
apps/api/composer/
│
├── __init__.py
├── models.py
├── srs.py                 # SRS composition logic
├── stories.py             # Story exports (JSON + MD)
├── traceability.py        # Matrix generator
├── api_spec.py            # API spec generator
├── trace_log.py           # Trace log JSONL generator
├── bundle.py              # Packaging, hashing, manifest
└── utils.py               # Sorting, formatting, deterministic helpers
```

This mirrors L1/L2/L3/L4 structure already in your repo.

## 3. Inputs & Data Contracts

L5 receives the following objects from the orchestrator:

- ContextPack
- StorySet
- QualityReport
- GapReport
- DomainPack

These are already produced in the L3 pipeline and validated in L4.

## 4. SRS Composer (srs.py)

### 4.1 SRS Outline (IEEE-830 Inspired)

Generated SRS follows this structure:

1. **Introduction**
   - Purpose
   - Project Scope
   - Definitions & Acronyms
   - References

2. **Overall Description**
   - System Perspective
   - User Classes & Characteristics
   - Assumptions & Constraints

3. **Functional Requirements**
   - Story list grouped by journeys
   - Acceptance criteria under each story

4. **Non-Functional Requirements (Optional MVP)**
   - NFR categories present in stories
   - Aggregated quality data

5. **Quality Summary**
   - INVEST scores
   - ISO-29148 scores
   - Ambiguity items

6. **Known Gaps (L4 Output)**
   - Missing journeys
   - Missing roles
   - Missing NFR categories

7. **Appendices**
   - Glossary
   - Revision history

📌 All sections are stable and deterministic (same input → same SRS).

## 5. Stories Export (stories.py)

### 5.1 JSON Export

`stories.json` contains:

- Canonical Story schema v1
- Acceptance Criteria
- Persona & journey linkage
- Unique story IDs

Sorted by:
- Journey (A-Z)
- Story title (A-Z)

### 5.2 Markdown Export

Each story is formatted as:

```markdown
## Story: <title>
**Persona:** …
**Journey:** …
**Description:** …
**Acceptance Criteria:**
- AC1…
- AC2…
```

## 6. Traceability Matrix (traceability.py)

Produces a CSV file with columns:

| story_id | title | persona | journey | nfr_tags | acceptance_criteria |

It helps in:

- Coverage auditing
- Linking requirements verification to NFRs
- Academic evaluation of completeness

Stories are sorted by `story_id` to maintain determinism.

## 7. API Specification Generator (api_spec.py)

This artifact infers basic API endpoints from:

- User intents within stories
- Journeys
- Story AC keywords (create, update, view, delete)

**Generated Format (Example):**

```markdown
# API Specification

## /appointments
- GET /appointments
- POST /appointments
- GET /appointments/{id}
- PATCH /appointments/{id}
```

This is a lightweight API mapping, not a full OpenAPI document.

## 8. Trace Log Generator (trace_log.py)

**Purpose:** Export complete pipeline execution trace for debugging, auditing, and academic evaluation.

### 8.1 Format: JSON Lines (JSONL)

Each line is a complete JSON object representing one trace event:

```jsonl
{"idx":0,"ts":"2025-12-15T12:01:03.120Z","agent":"Orchestrator","type":"run_started","data":{"run_id":"..."}}
{"idx":1,"ts":"2025-12-15T12:01:03.135Z","agent":"DDA","type":"domain_detected","data":{"domain":"hospital","confidence":0.94}}
{"idx":2,"ts":"2025-12-15T12:01:03.210Z","agent":"SystemAnalyst","type":"context_assembled","data":{"personas":3,"journeys":7}}
```

### 8.2 Event Schema

Each event contains:
- `idx` (int): Sequential event index
- `ts` (string): ISO-8601 timestamp with Z suffix
- `agent` (string): Component that emitted the event (Orchestrator, DDA, SystemAnalyst, BusinessAnalyst, QualityValidator, Composer)
- `type` (string): Event type (run_started, domain_detected, stories_generated, validation_completed, composer_done, etc.)
- `data` (object): Event-specific payload

### 8.3 Storage & Mirroring

Trace events are mirrored to two destinations:
1. **TRACE_QUEUES** (asyncio.Queue) — For live SSE streaming to UI
2. **RUN_TRACES** (in-memory list) — For L5 artifact generation

This ensures no events are lost and enables both real-time monitoring and post-run analysis.

### 8.4 Use Cases

- **Debugging**: Identify exactly where pipeline failures occurred
- **Performance Analysis**: Calculate time between events
- **Academic Evaluation**: Demonstrate multi-agent coordination
- **Audit Trail**: Complete record of AI decision-making process

## 9. Bundle Packaging (bundle.py)

### 8.1 Manifest (manifest.json)

Contains:

- Run ID
- Date
- Artifact list with `size_bytes`, `sha256` hash
- Domain & story statistics

### 9.2 ZIP Bundle

```
bundle.zip
│
├── srs.md
├── stories.json
├── stories.md
├── traceability.csv
├── api_spec.md
├── quality.json
├── trace.jsonl
└── manifest.json
```

## 10. Integration With Orchestrator (L3)

Modify `run_brief_pipeline()`:

```python
# L4 has finished → quality_report, gap_report available

emit("composer_started")

artifacts = composer.compose_all(
    context_pack=context_pack,
    story_set=story_set,
    quality_report=quality_report,
    gap_report=gap_report,
    domain_pack=domain_pack,
)

store_artifacts(run_id, artifacts)

emit("composer_done")
```

**Emit Trace Events:**

- `composer_started`
- `artifact_generated` (one per file)
- `composer_done`

This makes the Composer visible in the Trace UI.

## 11. API Endpoints (L0)

`/download/{id}/info` returns:

```json
{
  "ok": true,
  "data": {
    "session_id": "...",
    "status": "completed",
    "bundle": {...},
    "quality_report": {...},
    "gap_report": {...},
    "artifacts": [
      {"name": "stories.json", "url": "/download/{id}/artifact/stories.json", ...},
      {"name": "stories.md", "url": "/download/{id}/artifact/stories.md", ...},
      {"name": "srs.md", "url": "/download/{id}/artifact/srs.md", ...},
      {"name": "traceability.csv", "url": "/download/{id}/artifact/traceability.csv", ...},
      {"name": "api_spec.md", "url": "/download/{id}/artifact/api_spec.md", ...},
      {"name": "quality.json", "url": "/download/{id}/artifact/quality.json", ...},
      {"name": "trace.jsonl", "url": "/download/{id}/artifact/trace.jsonl", ...},
      {"name": "manifest.json", "url": "/download/{id}/artifact/manifest.json", ...},
      {"name": "bundle.zip", "url": "/download/{id}/artifact/bundle.zip", ...}
    ],
    "artifact_urls": {
      "stories.json": "/download/{id}/artifact/stories.json",
      ...
    }
  }
}
```

Primary endpoint:

- `GET /download/{id}/artifact/{name}` — Downloads individual artifacts

## 12. UI Integration

"Generated Artifacts" section displays dynamic cards:

- User Stories (Markdown)
- SRS Document
- Traceability Matrix
- API Specification
- Quality Report
- Trace Log
- Bundle (ZIP)

Cards show:
- File size and content type
- Enabled/disabled based on artifact availability
- Click opens artifact in new tab for download

## 13. Testing Strategy

### 🔍 Unit Tests (23 total)

- **Stories** (4 tests): JSON/MD determinism, grouping, empty sets
- **Traceability & API** (9 tests): CSV headers, sorting, resource inference, HTTP methods
- **Bundle** (6 tests): Manifest metadata, ZIP contents, hashes
- **Trace Log** (4 tests): JSONL format, Unicode support, determinism

### 🔍 Integration Test

- Trigger a full run → verify all 9 artifacts are present in `/download/{id}/info`.

## 14. Definition of Done (DoD)

- [x] All artifacts generated deterministically
- [x] Artifact metadata exposed through API
- [x] UI can download all files
- [x] Pipeline trace shows Composer events
- [x] Tests cover determinism + formatting
- [x] Updated documentation in PROGRESS.md and ARCHITECTURE.md
- [x] Trace log (trace.jsonl) captures complete pipeline execution

## 15. Future Work (L5.1+)

- DOCX export
- PDF export
- Full OpenAPI YAML generation
- AI-based glossary expansion
- Versioned SRS builds
