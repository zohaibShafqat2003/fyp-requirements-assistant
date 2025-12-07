# 🧭 L1 Domain Detection Refactor — Dynamic, Traceable, Override-Friendly

> **Goal:** Make domain detection dynamic and intelligent based on the user's brief, while keeping it deterministic, traceable, and override-able by the user.

---

## 1. Context & Motivation

### 📌 Current Situation

The Brief Page (L0) asks the user to explicitly select a `domain_hint` (Hospital / School / E-commerce).

The L1 DDA layer already has:
- `domain_catalog.yaml` with domain definitions
- `*_journeys.yaml` for journeys (OPD, Labs, Billing, etc.)
- `detector.py` with rules-first domain & journey detection

However, the UX currently feels **static**, because:
- The system relies on the user to choose the domain
- The "detector" is not visibly used to infer domain from the brief

### 📌 What We Want

1. User writes a **free-form brief** (title + scope + constraints)
2. System **automatically predicts** the domain from the brief
3. UI shows: **"Detected domain: Hospital (change?)"**
4. User can **override** the detection if needed
5. All decisions are **logged as TraceEvents** for debugging and demos

---

## 2. High-Level Design

The refactor uses a **hybrid, deterministic pipeline**:

1. **Rules-first keyword scoring** (mandatory)
2. **Optional embedding similarity** (later, if needed)
3. **LLM fallback classifier** (optional, future)
4. **User override always wins** (`domain_hint`)
5. **Trace everything** (scores, confidence, overrides)

The detection logic lives in **L1** (`apps/api/dda`), and the UI (L0) simply displays and allows override.

---

## 3. Desired Behavior (End State)

### 3.1 User Flow

#### 📌 Brief Submission

User fills:
- `title` — short project name
- `scope` — free text
- `constraints` — optional chips
- `domain_hint` — **now optional override** (instead of required)

#### 📌 Backend (L1 DDA)

1. Combines `title + scope + constraints` into one `brief_text`
2. Runs `DomainDetector` on `brief_text`:
   - Rules-based scoring using `domain_catalog.yaml`
   - Outputs:
     - `auto_domain` (e.g. `"hospital"`)
     - `scores` per domain
     - `confidence` (0–1)
3. If `domain_hint` is provided:
   - `final_domain = domain_hint`
   - `overridden = true`
4. Else:
   - `final_domain = auto_domain`
   - `overridden = false`

#### 📌 Trace Event

A `TraceEvent` is emitted:

```json
{
  "agent": "DomainDetector",
  "type": "domain_detected",
  "payload": {
    "auto_domain": "hospital",
    "final_domain": "hospital",
    "scores": { "hospital": 7, "school": 1, "ecommerce": 0 },
    "confidence": 0.92,
    "overridden": false
  }
}
```

#### 📌 UI (L0)

Shows detection info:
- **"Detected domain: Hospital (confidence 92%)"**

If user had set `domain_hint`, show:
- **"User override applied: final domain = School, auto detected = Hospital."**

This makes the system feel **intelligent and explainable**.

---

## 4. Technical Design

### 4.1 Domain Catalog

**📌 File:** `apps/api/dda/catalog/domain_catalog.yaml`

Extend/confirm catalog entries per domain:

```yaml
hospital:
  label: "Hospital Management"
  keywords:
    - patient
    - doctor
    - nurse
    - clinic
    - hospital
    - opd
    - ward
    - pharmacy
    - lab
    - prescription
  negative_keywords:
    - student
    - classroom
    - exam
    - cart
    - checkout

school:
  label: "School / Education"
  keywords:
    - student
    - teacher
    - class
    - exam
    - course
    - subject
    - grade
    - attendance
  negative_keywords:
    - patient
    - ward
    - pharmacy

ecommerce:
  label: "E-commerce Platform"
  keywords:
    - cart
    - checkout
    - product
    - order
    - customer
    - payment
    - shipping
    - inventory
  negative_keywords:
    - patient
    - student
    - teacher
```

This keeps the detection:
- ✅ Explicit
- ✅ Human-auditable
- ✅ Deterministic

### 4.2 DomainDetector Result Model

**📌 File:** `apps/api/dda/detector.py`

Introduce a clear result type:

```python
from dataclasses import dataclass
from typing import Dict

@dataclass
class DomainDetectionResult:
    domain: str                   # auto-detected domain (hospital/school/ecommerce)
    scores: Dict[str, int]        # raw scores per domain
    confidence: float             # 0.0–1.0
    reason: str                   # "rules" | "rules+embedding" | "fallback"
```

### 4.3 Detection Function

```python
def detect_domain_from_brief(brief_text: str) -> DomainDetectionResult:
    """
    Deterministically detect domain from free-text brief using:
      1) Keyword scoring from domain_catalog.yaml
      2) (Optional later) Embedding similarity for tie-breaker
    """
    # 1) normalize text
    text = brief_text.lower()

    # 2) load domain catalog (cached)
    catalog = load_domain_catalog()  # { "hospital": {...}, "school": {...}, ... }

    scores: dict[str, int] = {}

    for domain, cfg in catalog.items():
        score = 0
        for kw in cfg["keywords"]:
            if kw in text:
                score += 1
        for neg in cfg.get("negative_keywords", []):
            if neg in text:
                score -= 2
        scores[domain] = score

    # 3) choose best domain
    sorted_items = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    best_domain, best_score = sorted_items[0]
    second_score = sorted_items[1][1] if len(sorted_items) > 1 else 0

    # 4) compute confidence (simple deterministic heuristic)
    denom = max(best_score + max(second_score, 0), 1)
    confidence = max(min(best_score / denom, 1.0), 0.0)

    # 5) fallback if everything is very low
    if best_score <= 0:
        best_domain = "hospital"  # safe default, or "unknown"
        confidence = 0.1

    return DomainDetectionResult(
        domain=best_domain,
        scores=scores,
        confidence=confidence,
        reason="rules",
    )
```

> 🔍 **Note:** Embedding or LLM fallback can later update `domain` and `reason` but MUST keep behavior deterministic (fixed model + fixed seed).

### 4.4 Integration into `/dda/detect`

**📌 File:** `apps/api/routers/dda.py` (or equivalent router)

Before building `DomainPack`/`AgentConfig`, call the detector:

```python
def build_domain_pack_from_brief(brief: BriefInput) -> DomainPack:
    brief_text = "\n".join(
        [
            brief.title or "",
            brief.scope or "",
            " ".join(brief.constraints or []),
        ]
    )

    detection = detect_domain_from_brief(brief_text)

    if brief.domain_hint:
        final_domain = brief.domain_hint
        overridden = True
    else:
        final_domain = detection.domain
        overridden = False

    # emit trace event
    trace.emit(
        agent="DomainDetector",
        type="domain_detected",
        payload={
            "auto_domain": detection.domain,
            "final_domain": final_domain,
            "scores": detection.scores,
            "confidence": detection.confidence,
            "reason": detection.reason,
            "overridden": overridden,
        },
    )

    # use final_domain for DomainPack + AgentKit
    return build_domain_pack(final_domain, brief)
```

This ensures:
- ✅ Domain is always detected from brief
- ✅ `domain_hint` acts as explicit override, not primary source
- ✅ Every decision is logged

### 4.5 TraceEvent Shape

Existing `TraceEvent` schema can include:

```json
{
  "event_id": "uuid",
  "agent": "DomainDetector",
  "type": "domain_detected",
  "timestamp": "2025-12-07T10:00:00Z",
  "payload": {
    "auto_domain": "hospital",
    "final_domain": "school",
    "scores": {
      "hospital": 5,
      "school": 6,
      "ecommerce": 0
    },
    "confidence": 0.54,
    "reason": "rules",
    "overridden": true
  }
}
```

This will show clearly in the Run traces and be **excellent for demo/viva**.

---

## 5. UI (L0) Changes

### 5.1 Brief Form

**📌 File:** `apps/ui/src/app/page.tsx`

**Current:** `domain_hint` is required select.

**Refactor:**
- Make `domain_hint` **optional**, labeled as override.

**Suggested UX:**

| Field label | "Domain (optional override)" |
|-------------|------------------------------|
| Help text   | "Leave empty to let the system detect the domain from your brief. Only select if you want to force a specific domain." |

**Zod schema change in `@aimares/contracts`:**

```typescript
domain_hint: z.enum(["hospital","school","ecommerce"]).optional()
```

### 5.2 DDA Preview / Session Detail

**📌 File:** `apps/ui/src/app/sessions/[sessionId]/DdaPreviewPanel.tsx`

Display detection info from backend (part of preview/pack):

```tsx
{preview.detection && (
  <div className="mb-3 rounded border p-2 text-sm">
    <p>
      Detected domain: <strong>{preview.detection.final_domain}</strong>{" "}
      (auto: {preview.detection.auto_domain},{" "}
      confidence {Math.round(preview.detection.confidence * 100)}%)
    </p>
    {preview.detection.overridden && (
      <p className="text-xs text-muted-foreground">
        User override applied from brief form.
      </p>
    )}
  </div>
)}
```

This makes the intelligence **visible and understandable** for users and examiners.

---

## 6. Phased Implementation Plan

### Phase A — Backend-Only (L1)

#### 📌 Goals

- Dynamic domain detection from free-text brief
- User override respected
- Decisions logged to trace
- Determinism preserved

#### 📌 Tasks

- [ ] Update `domain_catalog.yaml` with keywords/negatives
- [ ] Implement `DomainDetectionResult` and `detect_domain_from_brief` in `detector.py`
- [ ] Integrate detection into `/dda/detect` (or equivalent builder)
- [ ] Emit `domain_detected` trace events
- [ ] Add/extend unit tests in:
  - `test_dda_detector.py`
  - `test_dda_api.py`

### Phase B — L0 UI Refactor

#### 📌 Goals

- Stop forcing user to select domain
- Show system-detected domain + confidence
- Allow manual override through brief form

#### 📌 Tasks

- [ ] Change Zod schema of `BriefInput` (`domain_hint` → optional)
- [ ] Update brief form UI / validation for optional override
- [ ] Extend `DdaPreviewPanel` / session detail view to show detection info
- [ ] Ensure traces related to detection are visible in the run trace UI

### Phase C — Optional Enhancements (Future)

#### 📌 Embedding-based tie-breaker

Use sentence embeddings for:
- Short canonical domain descriptions
- User brief text
- If scores are close, adjust domain + confidence

#### 📌 LLM fallback classifier (Gemini)

- Only when rules + embeddings are ambiguous
- Prompt returns small JSON with `{ domain, confidence }`
- Still deterministic (temperature 0, fixed prompt)

#### 📌 UI improvements

- Show low-confidence states: "We're not sure about the domain; please confirm."
- Add a "Re-run domain detection" button (optional)

---

## 7. Non-Goals / Out of Scope

- ❌ Changing the set of domains (Hospital / School / E-commerce remain)
- ❌ Implementing RAG (L2) in this refactor — handled in a separate L2 design
- ❌ Implementing all optional enhancements (embeddings, LLM fallback) immediately
- ❌ Modifying L3 orchestration logic — only the input domain is refined, not the pipeline stages

---

## 8. Risks & Mitigations

### 📌 Risk: Misclassification for very generic briefs

**Mitigation:**
- Keep domain override in UI
- Log low-confidence cases in trace
- Default to a safe domain when scores ≤ 0

### 📌 Risk: Confusion during demo if auto detection is wrong

**Mitigation:**
- Use realistic, well-phrased briefs
- Highlight override control
- Show trace panel to explain decisions

### 📌 Risk: Breaking existing flows

**Mitigation:**
- Maintain `domain_hint` support
- Add tests to ensure old flows (with explicit domain) still behave identically

---

## 9. Definition of Done (for this refactor)

- [ ] `/dda/detect` uses text-based domain detection by default
- [ ] `domain_hint` becomes optional override, not required input
- [ ] A `domain_detected` TraceEvent is emitted for each run
- [ ] `DomainDetectionResult` is deterministic for the same brief
- [ ] DDA Preview / Session UI shows:
  - Auto domain
  - Final domain
  - Confidence
  - Whether override was used
- [ ] All existing tests pass, plus new tests for detection logic and API behavior

---

## 10. Implementation Status (current)

- Keyword scoring is live via `domain_catalog.yaml` (`keywords` and `negative_keywords` per domain).
- `detect_domain_from_brief` (rules-only, deterministic) is implemented in `apps/api/dda/detector.py` and exported from `dda.__init__`.
- `detect_domain` respects `domain_hint` as an override and emits trace payloads with `auto_domain`, `final_domain`, per-domain scores, confidence, evidence, and `ontology_ref`.
- Tests cover scoring, fallback, and API override behavior (`tests/test_dda_detector.py`, `tests/test_dda_api.py`).

