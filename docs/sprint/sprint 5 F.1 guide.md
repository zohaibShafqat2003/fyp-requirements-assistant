# Sprint 5F.1 — Fix AF Journey Normalization Bug

## Sprint Execution Status (Updated 2026-04-24)

- Step 1 root-cause confirmation: complete
- Step 2 repairable-vs-fatal journey behavior: complete
- Step 3 universal alias map in runner: complete
- Step 4 slug/punctuation normalization (`_slug_key`): complete
- Step 5 canonical journey clamp helper: complete
- Step 6 clamp applied in BA AF runner path: complete
- Step 7 split repairs/errors (`ba_af_journey_repairs`, `ba_af_normalization_errors`): complete
- Step 8 candidate compare recomputed after clamp: complete
- Step 9 story count not hard-capped to 20: complete (no new clamp added)
- Step 10 debug fields persisted in state/thread/debug events: complete
- Step 11 BA terminal logs updated for repairs and normalization errors: complete
- Step 12 Sprint 5F tests added/updated: complete
- Follow-up alias expansion from active BA logs: complete
- Added repairs for `appointments_management`, `consultation_management`, `diagnostics_management`, `emergency_management`, and `patient_management`
- Verification: complete
- `apps/api/tests/sprint5f`: 26 passed
- `apps/api/tests/sprint5e`: 11 passed
- `apps/api/tests/sprint5d`: 9 passed
- `apps/api/tests/sprint5c`: 13 passed

## 1. Root cause

AF output produced extra journey labels such as:

- `administration,_management` -> `administration_management`
- `pharmacy_management` -> `prescription_management`

But allowed journeys are only canonical `context_pack.core_journeys` values, for example:

- `audit_and_compliance`
- `prescription_management`
- `transaction_processing`
- `patient_onboarding`

Runner then rejected AF with:

- `AF_NORMALIZATION_FAILED`

even when the value was clearly repairable.

## 2. Correct behavior

### Repairable alias

If AF emits `pharmacy_management`, and mapper converts it to `prescription_management`, and that mapped journey exists in `context_pack.core_journeys`, then repair it and continue.

### Fatal invalid journey

Fail only if:

- `raw_journey -> canonical_journey`
- and canonical journey is still not in allowed journeys.

## 3. Add universal journey alias map

Add near BA normalization helpers (preferably in `apps/api/maf/runner.py` or a shared BA helper):

```python
BA_JOURNEY_ALIAS_MAP = {
    # hospital/common capability labels
    "pharmacy_management": "prescription_management",
    "pharmacy_and_prescriptions": "prescription_management",
    "administration_management": "audit_and_compliance",
    "administration_privacy_and_audit": "audit_and_compliance",
    "administration_privacy_audit": "audit_and_compliance",
    "privacy_and_audit": "audit_and_compliance",
    "billing_and_insurance": "transaction_processing",
    "billing_management": "transaction_processing",
    "insurance_management": "transaction_processing",
    "emergency_and_admission": "patient_onboarding",
    "patient_registration_and_front_desk": "patient_onboarding",
    "consultation_and_clinical_workflows": "clinical_recording",
    "diagnostics_and_lab": "lab_management",
    "patient_portal_and_notifications": "appointment_management",

    # generic aliases
    "admin_management": "audit_and_compliance",
    "compliance_management": "audit_and_compliance",
    "reporting_and_dashboards": "reporting_analytics",
    "analytics_and_reporting": "reporting_analytics",
}
```

## 4. Normalize punctuation before alias lookup

Bad values can include punctuation (example: `administration,_management`). Add stronger slug normalization:

```python
import re

def _slug_key(value: str) -> str:
    s = str(value or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = re.sub(r"_+", "_", s)
    return s.strip("_")
```

Expected conversion:

- `administration,_management` -> `administration_management`

## 5. Add canonical journey clamp

```python
def clamp_story_journey(
    story: dict,
    allowed_journeys: set[str],
) -> tuple[dict | None, list[str]]:
    errors = []

    raw = story.get("journey")
    raw_key = _slug_key(raw)

    mapped = BA_JOURNEY_ALIAS_MAP.get(raw_key, raw_key)

    if mapped in allowed_journeys:
        story["journey"] = mapped
        return story, errors

    errors.append(f"invalid_journey:{raw}->{mapped}")
    return None, errors
```

## 6. Apply clamp after all AF repair steps

Run journey clamp after:

- AF generation
- capability quota injection
- generic repair
- trace enrichment
- evidence attachment

Runner/BA AF candidate path:

```python
allowed_journeys = set(context_pack.get("core_journeys") or [])

normalized_af_stories = []
normalization_errors = []

for story in af_stories:
    fixed, errs = clamp_story_journey(story, allowed_journeys)
    if fixed:
        normalized_af_stories.append(fixed)
    else:
        normalization_errors.extend(errs)

af_stories = normalized_af_stories
```

## 7. Do not fail if all invalids were repaired

Do not record repaired aliases as fatal errors.

Bad behavior:

```python
errors.append("invalid_journey:pharmacy_management->prescription_management")
fallback()
```

Correct behavior:

```python
repairs.append("journey_repaired:pharmacy_management->prescription_management")
continue
```

Use separate arrays:

- `ba_af_journey_repairs = []`
- `ba_af_normalization_errors = []`

Example:

```python
if raw_key != mapped and mapped in allowed_journeys:
    ba_af_journey_repairs.append(f"journey_repaired:{raw}->{mapped}")
else:
    ba_af_normalization_errors.append(f"invalid_journey:{raw}->{mapped}")
```

Fallback only when errors remain:

```python
if ba_af_normalization_errors:
    fallback_reason = "af_normalization_failed"
```

## 8. Recompute candidate compare after clamp

Before clamp, AF may show inflated/invalid unique journeys. Recompute on clamped stories:

```python
ba_candidate_compare = {
    "af_story_count": len(af_stories),
    "af_unique_journeys": len({s["journey"] for s in af_stories}),
    "af_unique_personas": len({s["persona"] for s in af_stories}),
}
```

Expected shape:

```json
{
  "af_story_count": 28,
  "af_unique_journeys": 10,
  "af_unique_personas": 8
}
```

## 9. Keep 28 stories

Do not cut to 20 just to mirror native.

Given:

- `"max_stories": 40`
- `"depth": "detailed"`
- `"output_pack": "full"`

Recommended range:

```python
target_min = 20
target_max = min(max_stories, 35)
```

So 28 is acceptable.

## 10. Add debug fields

Add to BA state:

```json
{
  "ba_af_journey_repairs": [
    "journey_repaired:pharmacy_management->prescription_management",
    "journey_repaired:administration,_management->audit_and_compliance"
  ],
  "ba_af_normalization_errors": []
}
```

## 11. Update terminal log

When repairs happen and AF is selected:

```text
[BA][MODE=ACTIVE][SOURCE=AF_LLM][REPAIRS=2] stories=28 journeys=10 personas=8
```

When fatal normalization fails:

```text
[BA][MODE=ACTIVE][SOURCE=AF_FALLBACK_TO_NATIVE][REASON=AF_NORMALIZATION_FAILED] errors=...
```

## 12. Add tests

Create/update Sprint 5F tests.

Test 1 — repairable aliases should not fail:

```python
def test_ba_af_repairable_journey_aliases_do_not_fallback():
    stories = [
        {"journey": "pharmacy_management", "persona": "Pharmacist"},
        {"journey": "administration,_management", "persona": "Hospital Admin"},
    ]

    allowed = {"prescription_management", "audit_and_compliance"}

    fixed, errors, repairs = normalize_af_journeys(stories, allowed)

    assert not errors
    assert fixed[0]["journey"] == "prescription_management"
    assert fixed[1]["journey"] == "audit_and_compliance"
    assert len(repairs) == 2
```

Test 2 — unknown journey should still fail:

```python
def test_ba_af_unknown_journey_still_fails():
    stories = [{"journey": "random_unknown_workflow"}]
    allowed = {"appointment_management"}

    fixed, errors, repairs = normalize_af_journeys(stories, allowed)

    assert errors
    assert not fixed
```

Test 3 — AF can be selected after repairs:

Assert:

- `ba_source == "af_llm"`
- `ba_fallback_reason is None`
- `ba_af_normalization_errors == []`
- `len(ba_af_journey_repairs) > 0`

## 13. Expected result after fix

Expected log:

```text
[BA][MODE=ACTIVE][SOURCE=AF_LLM][REPAIRS=2] stories=28 journeys=10 personas=8
```

Expected state:

```json
{
  "ba_source": "af_llm",
  "ba_fallback_reason": null,
  "ba_af_status": {
    "af_selected": true,
    "af_normalized": true,
    "af_quality_passed": true
  },
  "ba_af_normalization_errors": [],
  "ba_af_journey_repairs": [
    "journey_repaired:administration,_management->audit_and_compliance",
    "journey_repaired:pharmacy_management->prescription_management"
  ]
}
```

## Final recommendation

- Keep AF capable of producing 28 stories.
- Do not restrict AF story count for detailed prompts.
- Restrict only journey vocabulary to `context_pack.core_journeys`.
- Treat aliases as repairs, not fatal errors.
