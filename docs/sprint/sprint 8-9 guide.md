# ✅ Sprint 8/9 Complete Implementation Guide

## Governance Loop Hardening: Validator + GapApply

Your current run proves why Sprint 8 and 9 should be done together as one governance block.

The first `Validate` correctly routed to `Gap_Apply` because NFR coverage was missing: `availability`, `performance`, `reliability`, and `scalability`. After GapApply, coverage improved, but quality dropped from `0.73` to `0.522727`, and the system still moved to `Compose` with `last_guard = poison_pill` and `stop_reason = delta -0.2073 < min_quality_delta 0.05`.

So the fix is not just “make Validator stricter.” The real fix is:

```text
Validator detects exact problems.
AF Validator explains repair advice only.
GapAgent applies bounded repair actions.
Validator re-checks.
Runner accepts patch only if quality does not regress.
Composer marks best-effort when unresolved gaps remain.
```

---

# 🎯 Final Sprint 8/9 Goal

## ✅ Sprint 8: Validator Hardening

Validator becomes the official deterministic judge.

It must produce:

```text
story status: pass | warn | fail
reason codes per story
official quality score
coverage gaps
role drift issues
NFR coverage issues
repair_advice for GapApply
routing blockers
```

## ✅ Sprint 9: GapApply Hardening

GapApply becomes the controlled repair executor.

It must:

```text
use validator repair_advice
avoid weak NFR-only stories
prefer update_story/add_tag/add_nfr_control over add_story
report all patch actions
reject harmful patches
rerun Validator and compare before/after
```

---

# 🧱 Phase 0 — Create Sprint Branch and Baseline Evidence

## ✅ 0.1 Create branch

```bash
git checkout -b sprint-8-9-governance-loop
```

## ✅ 0.2 Save current broken-run evidence

Use your current run as the regression case:

```text
run_id = 01e9ff1b-76bc-49ff-92d5-c25f2f0c02f6
```

Important observed behavior:

```text
Before GapApply:
stories = 42
decision = gap_apply
quality_score = 0.73
gaps_count = 4

After GapApply:
stories = 45
decision = compose
quality_score = 0.522727
gaps_count = 1
remaining NFR = availability
stop_reason = delta -0.2073 < min_quality_delta 0.05
```

## ✅ 0.3 Exit criteria

Sprint 8/9 is done only when the same benchmark no longer silently composes after a harmful GapApply patch.

---

# 🧩 Phase 1 — Add Governance Data Models

## 📌 Files

```text
apps/api/validate/models.py
apps/api/maf/state/contracts.py
```

## ✅ 1.1 Add validation reason model

Add this to `validate/models.py`:

```python
from typing import Literal

class ValidationReason(BaseModel):
    code: str
    severity: Literal["info", "warn", "fail"]
    message: str
    evidence: list[str] = Field(default_factory=list)
    suggested_fix: str | None = None
```

## ✅ 1.2 Extend `StoryQuality`

Current `StoryQuality` has scores, notes, `avg_score`, `status`, and `thresholds_met`. Add reason codes:

```python
class StoryQuality(BaseModel):
    story_id: str
    invest: InvestScores
    iso: IsoScores
    notes: List[str] = Field(default_factory=list)

    avg_score: Optional[float] = None
    status: Optional[str] = None
    thresholds_met: Optional[bool] = None

    reasons: list[ValidationReason] = Field(default_factory=list)
    blocker: bool = False
```

## ✅ 1.3 Add repair advice models

```python
class StoryFixAdvice(BaseModel):
    story_id: str
    priority: Literal["high", "medium", "low"]
    issue_codes: list[str] = Field(default_factory=list)
    root_cause: str
    recommended_action: Literal[
        "update_story",
        "add_acceptance_criteria",
        "add_tag",
        "split_story",
        "dedupe_merge",
        "no_action"
    ]
    recommended_changes: list[str] = Field(default_factory=list)

class GapFixAdvice(BaseModel):
    gap_type: str
    gap_id: str
    priority: Literal["high", "medium", "low"]
    recommended_action: Literal[
        "update_existing_story",
        "add_story",
        "add_tag",
        "add_derived_nfr",
        "add_nfr_control",
        "dedupe_merge"
    ]
    rationale: str

class RepairAdvice(BaseModel):
    summary: str = ""
    priority_fixes: list[str] = Field(default_factory=list)
    story_fix_plan: list[StoryFixAdvice] = Field(default_factory=list)
    gap_fix_plan: list[GapFixAdvice] = Field(default_factory=list)
```

## ✅ 1.4 Add patch evaluation model

Add in `maf/state/contracts.py` or `validate/models.py`:

```python
class GapPatchEvaluation(BaseModel):
    patch_accepted: bool
    previous_quality_score: float
    new_quality_score: float
    quality_delta: float
    previous_gaps_count: int
    new_gaps_count: int
    remaining_high_gaps: int
    rejected_reasons: list[str] = Field(default_factory=list)
```

## ✅ Phase 1 exit criteria

The schema can represent:

```text
why a story failed
what should be fixed
what GapApply changed
whether the patch was accepted or rejected
```

---

# 🔍 Phase 2 — Harden Deterministic Validator

## 📌 Main file

```text
apps/api/maf/agents/validator.py
```

This file already uses deterministic functions such as `score_invest`, `score_iso`, `detect_ambiguities`, `dedupe_stories`, `compute_coverage`, and `evaluate_rag_grounding`.

## ✅ 2.1 Add reason-code builder

Create helper functions inside `validator.py` or a new file:

```text
apps/api/validate/reason_builder.py
```

Recommended helper:

```python
def add_reason(
    reasons: list[dict],
    *,
    code: str,
    severity: str,
    message: str,
    evidence: list[str] | None = None,
    suggested_fix: str | None = None,
) -> None:
    reasons.append({
        "code": code,
        "severity": severity,
        "message": message,
        "evidence": evidence or [],
        "suggested_fix": suggested_fix,
    })
```

## ✅ 2.2 Add story-level blockers

For each story, produce reasons for:

```text
low_invest_score
low_iso_score
weak_acceptance_criteria
ambiguous_term
persona_story_mismatch
role_drift_in_ac
role_drift_in_objective
empty_flow
missing_evidence
missing_trace_hints
nfr_story_has_empty_flow
nfr_story_should_be_derived_nfr
```

## ✅ 2.3 Detect hidden role drift

Current Validator reports `persona_mismatch_count = 0`, but your output has hidden conflicts like:

```text
Receptionist story AC says Nurse role must have RBAC permissions.
Doctor story AC says authorized Nurse roles can access records.
Nurse story AC says Patient persona must be validated.
```

Add this function:

```python
def detect_role_drift_in_story(
    story: dict[str, Any],
    allowed_roles: list[str],
) -> list[dict[str, Any]]:
    persona = str(story.get("persona") or "").strip()
    allowed = {r.lower(): r for r in allowed_roles}
    persona_low = persona.lower()

    text_parts = [
        str(story.get("title") or ""),
        str(story.get("story") or ""),
        str(story.get("objective") or ""),
        str(story.get("business_value") or ""),
        " ".join(str(x) for x in story.get("ac") or []),
        " ".join(str(x) for x in story.get("tags") or []),
    ]
    blob = " ".join(text_parts).lower()

    findings = []
    for role_low, role_original in allowed.items():
        if role_low == persona_low:
            continue
        if role_low in blob:
            findings.append({
                "code": "role_drift_in_story_content",
                "severity": "warn",
                "message": (
                    f"Story persona is '{persona}' but content references "
                    f"another canonical role '{role_original}'."
                ),
                "evidence": [role_original],
                "suggested_fix": (
                    f"Either change persona to '{role_original}' if correct, "
                    f"or rewrite AC/objective so only '{persona}' is responsible."
                ),
            })

    return findings
```

## ✅ 2.4 Detect NFR-only stories

Your current GapApply added stories like:

```text
Optimize Appointment Booking Response Times
Ensure Reliable Data Integrity for Lab Results
Handle Peak Load for Prescription Dispensing
```

These have:

```json
"flow": [],
"links": {},
"entities": [],
"linked_nfr_ids": []
```

They improve NFR coverage but damage quality.

Add:

```python
def looks_like_nfr_only_story(story: dict[str, Any]) -> bool:
    tags = {str(t).lower() for t in story.get("tags") or []}
    title = str(story.get("title") or "").lower()
    text = str(story.get("story") or "").lower()

    nfr_terms = {
        "performance", "reliability", "availability",
        "scalability", "security", "usability",
        "response time", "uptime", "peak load",
        "data integrity", "throughput"
    }

    has_nfr_tag = "nfr" in tags or bool(tags & nfr_terms)
    has_nfr_text = any(term in title or term in text for term in nfr_terms)

    return has_nfr_tag or has_nfr_text
```

Then fail or warn if:

```python
if looks_like_nfr_only_story(story) and not story.get("flow"):
    add_reason(
        reasons,
        code="nfr_story_empty_flow",
        severity="fail",
        message="NFR-like story has empty flow and should be represented as derived_nfr or nfr_control.",
        evidence=[story.get("title", "")],
        suggested_fix="Convert this into a derived NFR or attach measurable ACs/tags to an existing functional story.",
    )
```

## ✅ 2.5 Add missing traceability checks

Fail or warn if:

```text
links.rag_hit_ids empty
evidence_ids empty
trace_hints.api_hints empty
trace_hints.screen_hints empty
entities empty
```

Recommended logic:

```python
def traceability_reasons(story: dict[str, Any]) -> list[dict[str, Any]]:
    reasons = []
    evidence_ids = story.get("evidence_ids") or (story.get("links") or {}).get("rag_hit_ids") or []
    trace_hints = story.get("trace_hints") or {}

    if not evidence_ids:
        reasons.append({
            "code": "missing_evidence",
            "severity": "warn",
            "message": "Story has no evidence_ids or RAG links.",
            "evidence": [str(story.get("id") or "")],
            "suggested_fix": "Attach at least one RAG evidence ID or mark grounding_status as unverified.",
        })

    if not trace_hints.get("api_hints"):
        reasons.append({
            "code": "missing_api_trace_hint",
            "severity": "warn",
            "message": "Story has no API trace hints.",
            "evidence": [str(story.get("id") or "")],
            "suggested_fix": "Add API trace hints or mark this story as UI-only.",
        })

    return reasons
```

## ✅ 2.6 Make blocker status deterministic

Inside `validate_outputs()`, after scoring each story:

```python
story_reasons = []

if inv.total_invest < 4.3:
    add_reason(... code="low_invest_score", severity="warn" ...)

if iso.total_iso < 3.5:
    add_reason(... code="low_iso_score", severity="warn" ...)

for role_reason in detect_role_drift_in_story(s_norm, key_personas or []):
    story_reasons.append(role_reason)

for trace_reason in traceability_reasons(s_norm):
    story_reasons.append(trace_reason)

blocker = any(r["severity"] == "fail" for r in story_reasons)

if blocker:
    _s_status = "fail"
elif story_reasons and _s_status == "pass":
    _s_status = "warn"
```

## ✅ 2.7 Add official score components

Current `run_validator_agent()` computes score proxy from average INVEST + ISO:

```python
score = avg_invest + avg_iso
score_norm = score / 11.0
```

That exists now.

Keep it, but add a richer breakdown:

```python
report_dict["score_breakdown"] = {
    "story_quality_score": score_norm,
    "coverage_score": coverage_score,
    "role_governance_score": role_score,
    "traceability_score": traceability_score,
    "grounding_score": grounding_score,
}
```

Recommended final official score:

```python
official_quality_score = round(
    0.45 * story_quality_score +
    0.20 * coverage_score +
    0.15 * role_governance_score +
    0.10 * traceability_score +
    0.10 * grounding_score,
    6,
)
```

Store it:

```python
report_dict["global_summary"]["official_quality_score"] = official_quality_score
```

## ✅ Phase 2 exit criteria

Validator output must now answer:

```text
which stories failed
why they failed
which roles drifted
which NFRs are missing
which stories have empty flow/traceability
what GapApply should repair
```

---

# 🧠 Phase 3 — Convert AF Validator into Advisor Only

## 📌 File

```text
apps/api/af/agents/validator_agent.py
```

Right now real AF Validator asks the LLM to return full `quality_report` and `gap_report`, while mock mode calls deterministic `validate_outputs()`.

That should change.

## ✅ 3.1 New AF Validator contract

Replace:

```python
class ValidatorOut(BaseModel):
    quality_report: dict[str, Any]
    gap_report: dict[str, Any]
```

with:

```python
class ValidatorAdviceOut(BaseModel):
    repair_advice: dict[str, Any] = Field(default_factory=dict)
```

## ✅ 3.2 Always run deterministic Validator first

Inside `run_validator_agent_af()`:

```python
quality_report, gap_report = validate_outputs(
    stories=stories_d,
    domain=domain,
    ontology_ref=ontology_ref,
)
```

## ✅ 3.3 LLM only reads official report

Prompt should say:

```text
You are a validation advisor.
You are NOT allowed to change scores, statuses, thresholds, gap severity, or routing.
Use the official deterministic quality_report and gap_report only.
Return repair_advice only.
```

Example messages:

```python
messages = [
    {"role": "system", "content": instructions},
    {"role": "user", "content": f"official_quality_report={stable_json(quality_report)}"},
    {"role": "user", "content": f"official_gap_report={stable_json(gap_report)}"},
    {"role": "user", "content": f"stories={stable_json(stories_d)}"},
]
```

## ✅ 3.4 Merge advice into deterministic report

```python
if result.value is not None:
    quality_report["repair_advice"] = result.value.repair_advice
else:
    quality_report["repair_advice"] = {}

return AgentResult(
    output={
        "quality_report": quality_report,
        "gap_report": gap_report,
    },
    usage=result.usage,
    raw=result.raw_text,
)
```

## ✅ 3.5 Guardrail

Never accept these keys from LLM:

```text
quality_report.global_summary
gap_report.coverage
gap_report.dedupe
status
thresholds_met
severity
decision
```

## ✅ Phase 3 exit criteria

Even in:

```env
AF_AGENTS_MODE=active
```

the official scores remain deterministic.

---

# 🛠️ Phase 4 — Improve GapAgent Patch Strategy

## 📌 Files

```text
apps/api/maf/agents/gap_agent.py
apps/api/af/agents/gap_agent.py
```

Your AF GapAgent already has a good base: the LLM returns patch actions, and `_apply_af_gap_actions()` applies them deterministically. It supports `add_story`, `update_story`, and `add_tag`, then canonicalizes the final stories.

Now harden it.

---

## ✅ 4.1 Add repair advice input to GapAgent

In `run_gap_agent_af()`, it already receives:

```python
gap_report
quality_report
stories
domain_pack
```

Now ensure `repair_advice` is explicitly extracted:

```python
repair_advice = {}
if isinstance(quality_report, dict):
    repair_advice = quality_report.get("repair_advice") or {}
```

Add to messages:

```python
{"role": "user", "content": f"repair_advice={stable_json(repair_advice)}"}
```

---

## ✅ 4.2 Add stronger action taxonomy

Current actions:

```text
add_story
update_story
add_tag
```

Add more controlled actions:

```python
_ALLOWED_OPS = {
    "add_story",
    "update_story",
    "add_tag",
    "add_acceptance_criterion",
    "add_derived_nfr",
    "add_nfr_control",
    "dedupe_merge",
}
```

Update schema description:

```python
class GapAgentOut(BaseModel):
    actions: list[dict[str, Any]]
    patch: dict[str, Any] = Field(default_factory=dict)
```

Action examples:

```json
{
  "op": "add_acceptance_criterion",
  "story_id": "story_123",
  "ac": "System maintains 99.9 percent uptime measured over a rolling 30-day window."
}
```

```json
{
  "op": "add_derived_nfr",
  "nfr": {
    "id": "NFR-AVAIL-001",
    "category": "availability",
    "statement": "System must maintain 99.9 percent uptime over a rolling 30-day window.",
    "measurement": "uptime percentage",
    "target": "99.9 percent over 30 days",
    "linked_story_ids": ["story_123"]
  }
}
```

---

## ✅ 4.3 NFR gap repair rule

This is the most important Sprint 9 change.

For missing NFR category gaps:

```text
Do NOT add empty-flow NFR stories.
```

Instead use this priority order:

```text
1. update existing relevant story with NFR tag
2. add measurable AC to existing story
3. add derived_nfr
4. add nfr_control to dev_plan
5. add new story only if it is a real workflow story with flow/entities/traceability
```

Prompt rule:

```text
For nfr_category gaps, prefer add_tag, add_acceptance_criterion, add_derived_nfr, or add_nfr_control.
Do not create a standalone NFR story unless it has:
- persona from allowed roles
- journey from core journeys
- at least 3 flow steps
- at least 3 measurable ACs
- evidence/trace hints or grounding_status = unverified
```

## ✅ 4.4 Update deterministic MAF GapAgent too

In:

```text
apps/api/maf/agents/gap_agent.py
```

Current deterministic `_make_story_for_gap()` creates NFR stories for NFR gaps. That caused empty-flow NFR-like stories in your output.

Change `apply_gap_patches()`:

```python
if gap_type == "nfr_category":
    patch = _make_nfr_patch_for_existing_story(...)
else:
    story = _make_story_for_gap(...)
```

Recommended helper:

```python
def _make_nfr_patch_for_existing_story(
    *,
    gap: dict[str, Any],
    stories: list[dict[str, Any]],
) -> dict[str, Any]:
    nfr = str(gap.get("id") or "").strip().lower()

    target = _select_best_story_for_nfr(nfr, stories)
    if not target:
        return {
            "op": "add_derived_nfr",
            "nfr": _derived_nfr_for_category(nfr),
        }

    return {
        "op": "add_acceptance_criterion",
        "story_id": target["id"],
        "tag": nfr,
        "ac": _nfr_ac_for_category(nfr)[0],
    }
```

Target selection:

```python
def _select_best_story_for_nfr(nfr: str, stories: list[dict[str, Any]]) -> dict[str, Any] | None:
    keywords = {
        "availability": ["emergency", "admission", "patient", "portal", "critical", "lab"],
        "performance": ["appointment", "lookup", "billing", "queue"],
        "reliability": ["lab", "result", "clinical", "prescription"],
        "scalability": ["billing", "dispensing", "queue", "appointments"],
    }

    keys = keywords.get(nfr, [])
    for s in stories:
        blob = " ".join([
            str(s.get("title") or ""),
            str(s.get("story") or ""),
            str(s.get("journey") or ""),
            " ".join(s.get("tags") or []),
        ]).lower()

        if any(k in blob for k in keys):
            return s

    return stories[0] if stories else None
```

## ✅ Phase 4 exit criteria

GapApply no longer fixes NFR coverage by adding weak, empty-flow NFR stories.

---

# 🧪 Phase 5 — Harden `_apply_af_gap_actions()`

## 📌 File

```text
apps/api/af/agents/gap_agent.py
```

## ✅ 5.1 Block empty-flow `add_story`

Inside `_apply_af_gap_actions()`:

```python
if op == "add_story":
    new_story = action.get("story")
    if isinstance(new_story, dict):
        flow = list(new_story.get("flow") or [])
        ac = list(new_story.get("ac") or new_story.get("acceptance_criteria") or [])
        persona = str(new_story.get("persona") or "").strip()
        journey = str(new_story.get("journey") or "").strip()

        if len(flow) < 3:
            invalid_actions.append({
                "action": action,
                "error": "add_story rejected: flow must contain at least 3 steps"
            })
            continue

        if len(ac) < 3:
            invalid_actions.append({
                "action": action,
                "error": "add_story rejected: at least 3 ACs required"
            })
            continue

        if not persona or not journey:
            invalid_actions.append({
                "action": action,
                "error": "add_story rejected: persona and journey required"
            })
            continue
```

## ✅ 5.2 Block NFR-only story creation

```python
if op == "add_story" and _looks_like_nfr_only_story(new_story):
    if len(new_story.get("flow") or []) < 3:
        invalid_actions.append({
            "action": action,
            "error": "NFR-only story rejected; use add_derived_nfr or update_story instead."
        })
        continue
```

## ✅ 5.3 Add action metadata

Patch metadata should include:

```python
action_meta = {
    "actions_requested": len(actions),
    "actions_applied": applied_count,
    "actions_rejected": len(invalid_actions),
    "unknown_story_ids": unknown_ids,
    "blocked_updates": blocked_updates,
    "invalid_actions": invalid_actions,
    "added_story_count": added_story_count,
    "updated_story_count": updated_story_count,
    "added_tag_count": added_tag_count,
    "added_derived_nfr_count": added_derived_nfr_count,
}
```

## ✅ Phase 5 exit criteria

GapApply thread/checkpoint must tell:

```text
what was attempted
what was applied
what was rejected
why it was rejected
```

---

# 🔁 Phase 6 — Add Post-Gap Acceptance Gate

## 📌 Main file

```text
apps/api/maf/runner.py
```

Current runner detected the bad delta but still composed. The search results confirm the routing logic lives in `apps/api/maf/runner.py`, and your state shows `last_guard = poison_pill` with a negative quality delta.

## ✅ 6.1 Store pre-Gap state

Before running GapApply:

```python
pre_gap_stories = copy.deepcopy(state.stories or [])
pre_gap_quality = copy.deepcopy(state.quality_report or {})
pre_gap_gap_report = copy.deepcopy(state.gap_report or {})
pre_gap_score = _extract_official_quality_score(pre_gap_quality)
```

Helper:

```python
def _extract_official_quality_score(quality_report: dict[str, Any] | None) -> float:
    gs = (quality_report or {}).get("global_summary") or {}
    if "official_quality_score" in gs:
        return float(gs.get("official_quality_score") or 0.0)

    avg_invest = float(gs.get("avg_invest") or 0.0)
    avg_iso = float(gs.get("avg_iso") or 0.0)
    return round((avg_invest + avg_iso) / 11.0, 6)
```

## ✅ 6.2 After GapApply, run Validator and compare

After GapApply and second Validate:

```python
post_gap_score = _extract_official_quality_score(state.quality_report)
quality_delta = round(post_gap_score - pre_gap_score, 6)
```

## ✅ 6.3 Accept/reject patch

```python
def _evaluate_gap_patch(
    *,
    pre_quality: dict[str, Any],
    post_quality: dict[str, Any],
    pre_gap_report: dict[str, Any],
    post_gap_report: dict[str, Any],
    min_quality_delta: float,
) -> dict[str, Any]:
    pre_score = _extract_official_quality_score(pre_quality)
    post_score = _extract_official_quality_score(post_quality)

    pre_gaps = len(((pre_gap_report.get("coverage") or {}).get("gaps") or []))
    post_gaps = len(((post_gap_report.get("coverage") or {}).get("gaps") or []))

    post_high = [
        g for g in ((post_gap_report.get("coverage") or {}).get("gaps") or [])
        if str(g.get("severity") or "").lower() == "high"
    ]

    delta = round(post_score - pre_score, 6)
    rejected = []

    if delta < -0.02:
        rejected.append(f"quality_regression:{delta}")

    if post_gaps > pre_gaps:
        rejected.append("gap_count_increased")

    if len(post_high) > 0:
        rejected.append("remaining_high_severity_gaps")

    return {
        "patch_accepted": not rejected,
        "previous_quality_score": pre_score,
        "new_quality_score": post_score,
        "quality_delta": delta,
        "previous_gaps_count": pre_gaps,
        "new_gaps_count": post_gaps,
        "remaining_high_gaps": len(post_high),
        "rejected_reasons": rejected,
    }
}
```

## ✅ 6.4 Reject bad patch

If patch is harmful:

```python
if not patch_eval["patch_accepted"]:
    state = state.model_copy(update={
        "stories": pre_gap_stories,
        "quality_report": pre_gap_quality,
        "gap_report": pre_gap_gap_report,
        "routing": state.routing.model_copy(update={
            "last_guard": "gap_patch_rejected",
            "stop_reason": "; ".join(patch_eval["rejected_reasons"]),
            "last_decision": "compose_best_effort",
        }),
    })
```

## ✅ 6.5 Compose must not be normal when unresolved gaps remain

Use:

```text
compose_best_effort
```

not silent:

```text
compose
```

when:

```text
quality regressed
remaining high/medium gaps exist
max_iters reached
poison pill triggered
```

## ✅ Phase 6 exit criteria

The current bad run should no longer say normal `decision = compose` after a quality drop.

It should say something like:

```json
{
  "decision": "compose_best_effort",
  "last_guard": "gap_patch_rejected",
  "stop_reason": "quality_regression:-0.2073"
}
```

---

# 📢 Phase 7 — Improve Threads and Debug Output

## 📌 Files

```text
apps/api/maf/runner.py
apps/api/maf/agents/gap_agent.py
apps/api/af/agents/gap_agent.py
```

Your GapApply thread currently only shows:

```json
{
  "iter_no": 1,
  "stories": 45
}
```

That is not enough.

## ✅ 7.1 Add GapApply patch summary message

After GapApply, append:

```python
await append_message(
    db=db,
    run_id=run_id,
    agent_name=GAP_APPLY,
    role="assistant",
    content="patch_summary",
    content_json={
        "iter_no": state.iter_no,
        "stories_before": len(pre_gap_stories),
        "stories_after": len(state.stories or []),
        "patch": state.gap_patch or {},
        "targeted_gaps": targeted_gaps,
        "actions_applied": actions_applied,
        "actions_rejected": actions_rejected,
    },
)
```

## ✅ 7.2 Add post-gap evaluation message

```python
await append_message(
    db=db,
    run_id=run_id,
    agent_name=GAP_APPLY,
    role="assistant",
    content="patch_evaluation",
    content_json=patch_eval,
)
```

## ✅ 7.3 Validator thread should include reason summary

Current Validate message includes summary-level info. Add:

```python
"story_fail_count": failed,
"story_warn_count": warned,
"top_reason_codes": top_reason_codes,
"repair_advice_count": len(repair_advice.get("story_fix_plan", [])),
"official_quality_score": official_quality_score,
```

## ✅ Phase 7 exit criteria

`GET /maf/threads/{run_id}/Gap_Apply` must show:

```text
targeted gaps
patch actions
applied/rejected count
before/after quality score
patch accepted/rejected
remaining gaps
```

---

# 🧪 Phase 8 — Tests

## 📌 Create files

```text
apps/api/tests/validate/test_validator_governance.py
apps/api/tests/maf/test_gap_patch_acceptance.py
apps/api/tests/af/test_validator_advice_only.py
apps/api/tests/af/test_gap_actions_guardrails.py
```

---

## ✅ 8.1 Validator test: weak NFR story fails

```python
def test_validator_flags_nfr_story_with_empty_flow():
    stories = [{
        "id": "story_nfr_001",
        "title": "Improve system availability",
        "story": "As a Patient, I want the system to be available so that I can access services.",
        "persona": "Patient",
        "journey": "patient_onboarding",
        "flow": [],
        "ac": [
            "System should be available."
        ],
        "tags": ["nfr", "availability"],
    }]

    quality, gaps = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Patient"],
        core_journeys=["patient_onboarding"],
    )

    scores = quality["story_scores"]
    reasons = scores[0].get("reasons") or []

    assert scores[0]["status"] == "fail"
    assert any(r["code"] == "nfr_story_empty_flow" for r in reasons)
```

---

## ✅ 8.2 Validator test: role drift inside AC

```python
def test_validator_detects_role_drift_inside_acceptance_criteria():
    stories = [{
        "id": "story_role_drift",
        "title": "Receptionist follow-up booking",
        "story": "As a Receptionist, I want to book follow-up appointments so that patients continue care.",
        "persona": "Receptionist",
        "journey": "appointment_management",
        "flow": ["Open form", "Select patient", "Confirm booking"],
        "ac": [
            "Nurse role must have RBAC permissions to schedule patient appointments.",
            "Status change is recorded with timestamp and actor ID.",
            "Unauthorized access returns 403."
        ],
        "tags": ["appointment"],
    }]

    quality, _ = validate_outputs(
        stories=stories,
        domain="hospital",
        ontology_ref="hospital-v1",
        key_personas=["Patient", "Doctor", "Nurse", "Receptionist"],
        core_journeys=["appointment_management"],
    )

    reasons = quality["story_scores"][0].get("reasons") or []
    assert any(r["code"] == "role_drift_in_story_content" for r in reasons)
```

---

## ✅ 8.3 AF Validator test: cannot mutate official scores

```python
def test_af_validator_returns_advice_only_not_scores():
    # mock LLM output tries to return score fields
    # expected: runner keeps deterministic quality_report unchanged
    ...
```

Assert:

```python
assert output["quality_report"]["global_summary"]["avg_invest"] == deterministic_avg_invest
assert "repair_advice" in output["quality_report"]
```

---

## ✅ 8.4 GapAgent test: reject empty-flow add_story

```python
def test_gap_agent_rejects_empty_flow_added_story():
    stories = []
    actions = [{
        "op": "add_story",
        "story": {
            "id": "bad_story",
            "title": "Improve availability",
            "story": "As a Patient, I want availability so that the system works.",
            "persona": "Patient",
            "journey": "patient_onboarding",
            "flow": [],
            "ac": ["System should be available."],
            "tags": ["nfr", "availability"],
        }
    }]

    patched, meta = _apply_af_gap_actions(stories, actions, max_stories=50)

    assert len(patched) == 0
    assert meta["invalid_action_count"] == 1
```

---

## ✅ 8.5 Runner test: rejects quality regression

```python
def test_gap_patch_rejected_when_quality_drops():
    pre_quality = {
        "global_summary": {"official_quality_score": 0.73}
    }
    post_quality = {
        "global_summary": {"official_quality_score": 0.522727}
    }

    result = _evaluate_gap_patch(
        pre_quality=pre_quality,
        post_quality=post_quality,
        pre_gap_report={"coverage": {"gaps": [{"severity": "medium"}] * 4}},
        post_gap_report={"coverage": {"gaps": [{"severity": "medium"}]}},
        min_quality_delta=0.05,
    )

    assert result["patch_accepted"] is False
    assert any("quality_regression" in r for r in result["rejected_reasons"])
```

---

# 🚀 Phase 9 — End-to-End Verification

## ✅ 9.1 Run server

```powershell
cd apps/api

$env:USE_MAF="1"
$env:AF_ENABLED="1"
$env:AF_AGENTS_MODE="active"
$env:AF_MOCK_MODE="0"
$env:MAF_RAG_MODE="per_step"
$env:MAF_RAG_K="8"
$env:MAF_MAX_ITERS="2"
$env:MAF_MIN_QUALITY_DELTA="0.05"
$env:LLM_TEMPERATURE="0.0"
$env:ORCHESTRATOR_SEED="42"

.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

## ✅ 9.2 Run same hospital benchmark

```http
POST http://localhost:8000/maf/hello
```

## ✅ 9.3 Inspect checkpoints

```http
GET http://localhost:8000/maf/checkpoints/{run_id}
GET http://localhost:8000/maf/debug/state/{run_id}/Validate
GET http://localhost:8000/maf/debug/state/{run_id}/Gap_Apply
GET http://localhost:8000/maf/threads/{run_id}/Validate
GET http://localhost:8000/maf/threads/{run_id}/Gap_Apply
```

## ✅ 9.4 Expected output after fix

First Validate:

```json
{
  "decision": "gap_apply",
  "gaps_count": 4,
  "missing_nfrs": ["availability", "performance", "reliability", "scalability"],
  "repair_advice": {
    "gap_fix_plan": [...]
  }
}
```

GapApply:

```json
{
  "patch_summary": {
    "actions_requested": 4,
    "actions_applied": 4,
    "actions_rejected": 0,
    "added_story_count": 0,
    "updated_story_count": 3,
    "added_derived_nfr_count": 1
  }
}
```

Second Validate:

```json
{
  "decision": "compose",
  "quality_delta": 0.0 or positive,
  "gaps_count": 0,
  "patch_accepted": true
}
```

Or, if quality still drops:

```json
{
  "decision": "compose_best_effort",
  "last_guard": "gap_patch_rejected",
  "stop_reason": "quality_regression:-0.2073",
  "patch_accepted": false
}
```

---

# 📦 Phase 10 — Commit Plan

Use small commits.

```bash
git add apps/api/validate/models.py
git commit -m "sprint8: add validation reason and repair advice schemas"
```

```bash
git add apps/api/maf/agents/validator.py apps/api/validate/
git commit -m "sprint8: add deterministic story reason codes and role drift checks"
```

```bash
git add apps/api/af/agents/validator_agent.py
git commit -m "sprint8: make AF validator advice-only"
```

```bash
git add apps/api/maf/agents/gap_agent.py apps/api/af/agents/gap_agent.py
git commit -m "sprint9: harden gap actions and avoid weak NFR stories"
```

```bash
git add apps/api/maf/runner.py
git commit -m "sprint9: reject gap patches that regress quality"
```

```bash
git add apps/api/tests/
git commit -m "sprint8-9: add governance loop regression tests"
```

---

# ✅ Final Definition of Done

Sprint 8/9 is complete when:

```text
Validator:
✅ official score is deterministic
✅ each story has reason codes
✅ role drift inside AC/objective/tags is detected
✅ weak NFR-only stories are flagged
✅ repair_advice is generated
✅ AF Validator cannot override scores

GapApply:
✅ uses repair_advice
✅ does not add empty-flow NFR stories
✅ patch actions are bounded and guarded
✅ all actions are logged
✅ invalid actions are rejected with reasons

Runner:
✅ compares pre/post validation
✅ rejects harmful patches
✅ does not silently compose after quality regression
✅ marks best-effort compose when unresolved gaps remain

Tests:
✅ validator governance tests pass
✅ AF validator advice-only test passes
✅ gap action guardrail tests pass
✅ hospital benchmark regression passes
```

## ✅ Recommended order

```text
1. Validator reason codes
2. Role drift + NFR-only story checks
3. AF Validator advice-only
4. GapAgent NFR repair strategy
5. Patch action guardrails
6. Post-Gap acceptance gate
7. Thread/debug visibility
8. Regression tests
```

This will directly fix the current failure pattern: GapApply improves coverage but damages quality, and the runner still composes.

## Implementation Status (2026-04-30)

### Completed in this pass (Phase 0–2)
- Phase 0 baseline freeze documented in:
  - `docs/debug/sprint8/SPRINT8_PHASE0_BASELINE_GOVERNANCE.md`
- Phase 1 schema additions implemented:
  - `validate/models.py`: `ValidationReason`, `StoryFixAdvice`, `GapFixAdvice`, `RepairAdvice`, `StoryQuality.reasons`, `StoryQuality.blocker`
  - `maf/state/contracts.py`: `GapPatchEvaluation` + optional `RunState.gap_patch_evaluation`
- Phase 2 deterministic validator hardening implemented:
  - reason-code emission per story
  - role drift detection from story content
  - NFR-only empty-flow fail detection
  - traceability reason checks
  - deterministic status resolution (`fail` > `warn` > score-only)
  - `global_summary.score_breakdown` and `global_summary.official_quality_score`
  - deterministic `repair_advice` output for GapApply planning

### Completed in this pass (Phase 3-4)
- Phase 3 AF Validator converted to advice-only with deterministic score ownership:
  - `apps/api/af/agents/validator_agent.py`
  - native deterministic `validate_outputs(...)` remains authoritative
  - AF output schema now returns `repair_advice` only
  - forbidden override keys are sanitized before merge
  - runner-facing output contract is unchanged: `{quality_report, gap_report}`
- Phase 4 GapApply hardening implemented:
  - `apps/api/af/agents/gap_agent.py`
  - expanded bounded op taxonomy:
    - `add_acceptance_criterion`, `add_derived_nfr`, `add_nfr_control`, `dedupe_merge`
  - hard `add_story` guards:
    - persona + journey required
    - flow length >= 3
    - acceptance criteria count >= 3
    - NFR-only empty-flow creation rejected
  - `repair_advice` is now injected into AF Gap prompt context
  - telemetry expanded with requested/applied/rejected totals, per-op counts, and rejection reasons
- Deterministic MAF gap strategy updated for `nfr_category`:
  - `apps/api/maf/agents/gap_agent.py`
  - no automatic weak standalone NFR story creation for `nfr_category`
  - prefers patching existing functional story with measurable NFR AC/tag
  - falls back to derived NFR control metadata when no suitable target story exists

### Completed in this pass (Phase 5-7)
- Phase 5 AF gap telemetry contract finalized:
  - canonical keys added: `actions_requested`, `actions_applied`, `actions_rejected`, `rejected_reasons`
  - compatibility aliases retained: `requested_action_count`, `applied_action_count`, `rejected_action_count`, `rejected_action_reasons`
  - canonical per-op counters added: `op_counts_requested`, `op_counts_applied`, `op_counts_rejected`
  - deterministic rejection reason codes added (for example `reject_short_flow`, `reject_missing_persona`, `reject_invalid_action`, `reject_story_not_found`)
- Phase 6 post-gap acceptance gate added in runner:
  - helper `_extract_official_quality_score(...)` prefers `official_quality_score` and falls back to normalized INVEST+ISO
  - helper `_evaluate_gap_patch(...)` evaluates regression/increased gaps/remaining high-severity gaps
  - GAP_APPLY pre-snapshot captured and evaluated in next VALIDATE
  - rejected patch path now rolls back to pre-gap stories + reports and marks `last_guard=gap_patch_rejected`, `best_effort=true`
  - routing decision domain remains backward-compatible (`compose|gap_apply`)
- Phase 7 observability upgrade implemented:
  - `Gap_Apply agent_completed` now emits rich patch summary payload
  - `Gap_Apply patch_evaluation` thread message emitted after validation
  - `Validate agent_completed` now includes governance reason summary fields
  - additive debug state fields persisted: `gap_patch_summary`, `validate_reason_summary`
- Sprint tests added/updated for Phase 5–7:
  - `apps/api/tests/test_af_gap_actions.py`
  - `apps/api/tests/sprint8/test_governance_models_and_routing_compat.py`
  - `apps/api/tests/sprint8/test_phase7_thread_observability.py`

### Completed in this pass (Phase 8)
- Canonical Phase 8 test suite added (guide paths):
  - `apps/api/tests/validate/test_validator_governance.py`
  - `apps/api/tests/maf/test_gap_patch_acceptance.py`
  - `apps/api/tests/af/test_validator_advice_only.py`
  - `apps/api/tests/af/test_gap_actions_guardrails.py`
- Root-invocation stability for regression suite:
  - `apps/api/tests/sprint8/conftest.py` added so `apps/api` imports resolve when running pytest from repo root.
- Acceptance command outputs:
  - `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/validate/test_validator_governance.py apps/api/tests/maf/test_gap_patch_acceptance.py apps/api/tests/af/test_validator_advice_only.py apps/api/tests/af/test_gap_actions_guardrails.py -q`
  - result: `16 passed in 2.37s`
  - `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/sprint8 -q`
  - result: `14 passed in 2.40s`
- Deferred gaps (explicit debt):
  - No Phase 8 test-coverage debt remains for planned validator/advice-only/gap-guardrail/patch-acceptance scenarios.
  - Runtime/domain debts tracked earlier (for example unresolved LeadDev UI/API closure items) remain out of scope for Phase 8 tests and are intentionally unchanged here.

### Completed in this pass (Validator Repair-Advice Hardening, Pre-GapAgent)
- Deterministic validator advice generation upgraded in `apps/api/maf/agents/validator.py`:
  - NFR gap advice now prefers `patch_existing_story` (never defaults NFR to `add_story`).
  - Added deterministic NFR target story selection (`target_story_ids`) using story keyword/flow/AC/evidence scoring.
  - Added reason-code action mapping and NFR repair template generation for stable `story_fix_plan` / `gap_fix_plan`.
  - Added `validator_governance` output block with deterministic-score authority flags.
- AF validator merge safety upgraded in `apps/api/af/agents/validator_agent.py`:
  - Removed deterministic advice wipe (`repair_advice` now preserved by default).
  - Added deterministic-first merge (`_merge_repair_advice`) so AF cannot delete deterministic `story_fix_plan` or `gap_fix_plan`.
  - AF remains advice-only; score/status/coverage override keys are still sanitized.
- Validate observability updated in `apps/api/maf/runner.py`:
  - `repair_advice_count` now equals `len(story_fix_plan) + len(gap_fix_plan)`.
- New tests added:
  - `apps/api/tests/sprint8/test_validator_repair_advice.py`
- Verification:
  - `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/sprint8/test_validator_repair_advice.py apps/api/tests/sprint8/test_phase3_4_validator_gap.py apps/api/tests/sprint8/test_validator_governance_phase0_2.py -q` -> `11 passed`
  - `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/sprint8 -q` -> `18 passed`

### Completed in this pass (Next Step Plan: Validator + Gap Loop Stabilization)
- Phase 1 complete (`maf/agents/validator.py`):
  - `_looks_like_nfr_only_story(...)` now requires NFR text + missing functional shape; tag-only signals no longer classify a story as NFR-only.
- Phase 2 complete (`maf/runner.py`):
  - added `_should_route_to_gap_apply(...)`.
  - routing no longer uses warning-only state as a blocker; zero-gap/zero-fail path composes.
- Phase 3 complete (`maf/runner.py`):
  - added `_has_gap_work(...)`.
  - GAP_APPLY now short-circuits to deterministic no-op patch metadata when no blocking gaps/failed stories exist.
- Phase 4-6 complete (`af/agents/gap_agent.py`):
  - prompt strengthened to prioritize `repair_advice.gap_fix_plan`, `target_story_ids`, and `preferred_ops`.
  - deterministic guard added: reject NFR `add_story` when repair advice provides usable patch targets.
  - `add_acceptance_criterion` now also updates NFR tags, `linked_nfr_ids`, and `trace_hints.nfr_hint_ids`.
  - telemetry-driven `_build_patch_summary(...)` added and enforced in AF patch output.
- Phase 7 complete (`maf/runner.py` + `maf/state/contracts.py`):
  - added `_story_metadata_score(...)`.
  - `_evaluate_gap_patch(...)` now includes metadata regression and no-effect rejection rules.
  - `GapPatchEvaluation` extended with optional metadata fields: `pre_metadata_score`, `post_metadata_score`, `metadata_delta`.
- Phase 8 tests added:
  - `apps/api/tests/sprint8/test_nfr_only_detector_precision.py`
  - `apps/api/tests/sprint8/test_validator_routing_no_unneeded_gap.py`
  - `apps/api/tests/sprint8/test_gapagent_repair_advice_consumption.py`
  - `apps/api/tests/sprint8/test_gap_patch_metadata_regression.py`
- Verification (completed):
  - `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/sprint8 -q` -> `24 passed in 6.84s`
  - `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/test_af_gap_actions.py apps/api/tests/sprint5d/test_gap_apply_nfr_quarantine.py -q` -> `14 passed in 2.88s`
- Remaining manual verification (Phase 9):
  - run hospital benchmark and verify Validate->GapApply->Validate loop behavior via threads/debug endpoints.

### Completed in this pass (Sprint 8/9 Closure: Governance Gate + Semantic Drift)
- Governance gate consistency implemented:
  - `validate/cross_checks.py` now treats `system_internal` as allowed only on internal endpoints.
  - Internal use emits informational rule `internal_authz_role_allowed`.
  - Public use of `system_internal` emits high violation `endpoint_authz_role_not_allowed` with explicit reason `system_internal_on_public_endpoint`.
- Runner governance behavior is now state-backed and deterministic:
  - Added `governance_summary` to run state contracts (additive).
  - Validate step now persists governance summary each cycle and syncs high-governance tags into `run_warnings`.
  - `_count_governance_high_violations(...)` now reads `state.governance_summary.high_count` as source of truth.
  - Validate payload now includes:
    - `governance_policy.system_internal_internal_only=true`
    - `governance_high_count`
    - `governance_blocking`
    - `governance_violation_codes`
    - `system_internal_internal_allowed_count`
    - `system_internal_public_rejected_count`
- Semantic drift detection added in deterministic validator (warn-level):
  - `persona_objective_role_drift`
  - `persona_flow_role_drift`
  - `persona_subject_domain_drift`
  - New codes are emitted in `story_scores[].reasons` and counted in validate summary via `semantic_drift_count`.
- Verification:
  - `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/sprint8/test_governance_gate_consistency.py apps/api/tests/sprint8/test_validator_semantic_drift.py -q` -> `6 passed in 3.00s`
  - `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/sprint8 -q` -> `30 passed in 3.16s`
- Remaining runtime check:
  - Re-run hospital benchmark to confirm final thread/debug behavior end-to-end in live pipeline logs.

### Completed in this pass (Final Patch: Gap Acceptance Tolerance + Best-Effort Compose Guard)
- Patch acceptance tolerance added in `apps/api/maf/runner.py`:
  - constants introduced:
    - `QUALITY_DIP_TOLERANCE_WHEN_CLOSING_ALL_GAPS = -0.025`
    - `MIN_METADATA_DELTA_WHEN_CLOSING_ALL_GAPS = 0.0`
  - `_evaluate_gap_patch(...)` now allows small quality dips when:
    - all remaining gaps close (`pre_gaps > 0` and `post_gaps == 0`)
    - metadata is safe (`metadata_delta >= 0.0`)
    - no high gaps remain (`remaining_high_gaps == 0`)
  - additive diagnostics emitted:
    - `closed_all_gaps`
    - `quality_dip_tolerance_applied`
    - `quality_dip_within_tolerance`
    - `metadata_safe_for_tolerance`
- Final compose guard semantics hardened in Validate step:
  - after decision + patch-eval override, unresolved blockers are re-checked from state:
    - `gaps_count`, `story_fail_count`, `governance_high_count`
  - if compose is reached with blockers, guard is forced to:
    - `compose_best_effort_unresolved_gaps`
  - `stop_reason` now records unresolved blocker counts + previous guard/reason.
  - warning tag `best_effort_stop:compose_best_effort_unresolved_gaps` is persisted.
- `GapPatchEvaluation` schema extended (additive) in `apps/api/maf/state/contracts.py`:
  - `closed_all_gaps`
  - `quality_dip_tolerance_applied`
  - `quality_dip_within_tolerance`
  - `metadata_safe_for_tolerance`
- Tests added/updated:
  - `apps/api/tests/maf/test_gap_patch_acceptance.py`
    - tolerance acceptance case (2→0 gaps with small dip)
    - too-large dip rejection case
    - unresolved compose guard assertion updated
  - `apps/api/tests/sprint8/test_phase7_thread_observability.py`
    - final guard assertion updated to `compose_best_effort_unresolved_gaps`
- Verification:
  - `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/maf/test_gap_patch_acceptance.py apps/api/tests/sprint8/test_phase7_thread_observability.py -q` -> `7 passed in 4.22s`
  - `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/sprint8 -q` -> `30 passed in 4.31s`
  - `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/maf/test_gap_patch_acceptance.py -q` -> `6 passed in 4.06s`

### Completed in this pass (UI Visibility: Real BA/UIUX/LeadDev + Governance Outcomes)
- Pipeline cards now include source-of-truth proof for node checkpoints:
  - `Business_Analyze` card: source badge + checkpoint fingerprint (`idx`, short `state_sha256`)
  - `UIUX_Design` card: source badge + checkpoint fingerprint
  - `LeadDev_Plan` card: source badge + checkpoint fingerprint
- Added integrity guards on BA/UIUX/LeadDev cards:
  - explicit warning when expected payload is missing (`stories`, `uiux_pack.screens`, `dev_plan`)
  - cards show checkpoint-missing guidance instead of implying merged/fallback output.
- Validate card now surfaces governance metrics:
  - `official_quality_score`
  - `repair_advice_count`
  - final decision, guard, and blocker counts.
- GapApply card now surfaces:
  - patch accepted/rejected state
  - gaps before/after
  - actions applied/rejected
  - rejected reasons
  - no-op indicator.
- Run Intelligence panel extended with Governance Outcome + DevPlan visibility:
  - official score, repair advice count, patch status, decision/guard, gaps before/after
  - `models` and `tasks` counts alongside stories/screens/endpoints.
- Added shared UI normalizer for governance metrics:
  - `apps/ui/src/lib/pipeline/governance.ts`
  - used by pipeline cards and right-panel summary to avoid metric drift.

### Completed in this pass (Sprint 10 Document Formats + Trust Audit)
- Added deterministic document exporter:
  - `apps/api/composer/document_export.py`
  - outputs DOCX/PDF variants from canonical markdown (`markdown_to_docx`, `markdown_to_pdf`, `export_document_variants`).
- Added artifact trust audit module:
  - `apps/api/composer/artifact_audit.py`
  - validates required Sprint-10 artifacts and reports missing/empty files.
- Wired compose flow to generate DOCX/PDF variants for:
  - `srs`, `stories`, `uiux_spec`, `api_spec`, `devplan_spec`, `leaddev_engineering_spec`.
- Added strict-by-flag audit gate in compose:
  - env flag `MAF_STRICT_ARTIFACT_FORMAT_AUDIT` (default `0`).
  - strict mode raises runtime error when required variants are missing/empty.
  - audit result is persisted in `maf_meta.artifact_format_audit`.
- Updated frontend artifact visibility for new formats:
  - added kind labels/grouping for `*_docx` and `*_pdf` artifacts in pipeline artifact cards.
- Added/updated tests:
  - `apps/api/tests/composer/test_document_export.py`
  - `apps/api/tests/composer/test_sprint10_artifact_formats.py`
  - `apps/api/tests/composer/test_sprint10_bundle_contains_formats.py`
  - `apps/api/tests/composer/test_sprint10_manifest_formats.py`
  - `apps/api/tests/composer/test_sprint10_compose_audit_gate.py`
- Verification:
  - `cd apps/api && .venv/Scripts/python.exe -m pytest tests/composer -q` -> `8 passed`
