# DDA Pipeline Fix Plan — 10-Phase Guide

> **Goal**: Fix DDA first, then stabilize the full pipeline.  
> **Created**: 2026-03-12 | **Revised**: 2026-03-12 (v2 — Phase 7 split early/late, Phase 3 brief-role-first order, Phase 8 parity check added)  
> **Cross-referenced against**: actual implementation in `apps/api/`

---

## Why This Order

| Root Cause | Evidence |
|---|---|
| Persona drift (`Clerk`, `Staff`, `Billing Operator`) still appearing in stories and APIs | `maf/agents/business_analyst.py`, `composer/api_spec.py` |
| DDA had actor override + domain drift risks (one persona fix applied 2026-03-07) | `DOMAIN-DETECTION-LAYER-REVIEW.md` |
| AF active mode can let `context_pack.domain` drift from DDA result without an explicit guard | `maf/runner.py` SYSTEM_ANALYZE block |
| Pipeline is sequential: DDA → SA → BA → UIUX → LeadDev → Validator → Compose; upstream instability contaminates everything | `maf/runner.py` flow |
| Traceability export shows output mismatch + broken linkage despite bundle/checksum generation | `composer/traceability.py` |

**Rule**: Fix who the system thinks the actors/domain are → fix how they propagate → harden validation/export → optimize retrieval.

---

## Phase 1 — Canonical Domain and Persona Governance at DDA 🔒

**Goal**: Make DDA the single source of truth for domain and allowed role vocabulary.

### Implementation Status

| Item | File | Status |
|---|---|---|
| `state.domain_id` (slug-only canonical field) | `maf/runner.py`, `maf/workflow.py` | ❌ Not yet — `domain_pack.domain` is still the human-readable label everywhere |
| `state.rich_roles` injected into `agent_kit` after DDA_PREPARE | `maf/runner.py` ~line 800+ | ✅ Fixed 2026-03-07 |
| UI domain id → backend canonical id normalization at router | `routers/maf.py` | ❌ `healthcare` and `finance` pass through unnormalized |
| `domain_hint` strict validation (reject unknowns) | `dda/detector.py` `detect_domain()` | ❌ Unknown hint becomes final domain with `ontology_ref=<unknown>-v1` |
| RAG domain label vs id consistency | `maf/runner.py` `_domain_id_from_domain_pack()` | ⚠️ Partial — uses ontology_ref prefix heuristic, not a dedicated slug field |

### What to Build

```python
# dda/models.py — DomainPack: add domain_id field
class DomainPack(BaseModel):
    domain_id: str  # NEW — slug only (e.g. "hospital"), logic/routing field
    domain: str     # EXISTING — display label only (e.g. "Hospital Management")
    ...

# dda/detector.py — detect_domain(): populate domain_id + validate hint
KNOWN_DOMAIN_IDS = {"hospital", "school", "ecommerce", "finance"}
UI_DOMAIN_ALIAS = {"healthcare": "hospital", "finance": "finance"}

if hint and hint not in KNOWN_DOMAIN_IDS and hint not in UI_DOMAIN_ALIAS:
    raise ValueError(f"Unknown domain_hint '{hint}'. Must be one of {KNOWN_DOMAIN_IDS}")

# routers/maf.py — normalize UI domain ids before DDA
UI_TO_CANONICAL = {"healthcare": "hospital", "ecommerce": "ecommerce", "finance": "finance"}
brief["domain_hint"] = UI_TO_CANONICAL.get(rich_brief.get("domain"), rich_brief.get("domain"))
```

### Exit Criteria
- [ ] Same brief run 3× → same `domain_id`
- [ ] `brief.roles` survive into state without silent replacement
- [ ] Unknown `domain_hint` fails deterministically
- [ ] No downstream pack uses a different domain string than canonical `state.domain_id`

---

## Phase 2 — Lock AF Active Mode Against Context Drift 🧭

**Goal**: Prevent AF active SYSTEM_ANALYZE outputs from overwriting canonical domain/persona state.

### Implementation Status

| Item | File | Status |
|---|---|---|
| `state.domain_id` written at DDA_PREPARE | `maf/runner.py` | ❌ Depends on Phase 1 |
| `state.rich_roles` written at DDA_PREPARE | `maf/runner.py` | ✅ Done |
| Reconciliation step after AF SYSTEM_ANALYZE | `maf/runner.py` SYSTEM_ANALYZE block | ❌ Missing |
| Guard: AF output personas outside allowed set rejected | `maf/runner.py` | ❌ Missing |

### What to Build

```python
# maf/runner.py — after SYSTEM_ANALYZE (AF active branch)
if af_agents_mode == "active" and context_pack:
    # Reconciliation: force domain back to canonical
    canonical_domain_id = state.domain_id  # from Phase 1
    if context_pack.get("domain") != canonical_domain_id:
        logger.warning(
            "af_context_pack_domain_drift: AF returned '%s', expected '%s'",
            context_pack.get("domain"), canonical_domain_id
        )
        context_pack["domain"] = canonical_domain_id

    # Force key_personas to include ALL canonical roles
    canonical_roles = set(state.rich_roles or [])
    existing = set(context_pack.get("key_personas") or [])
    if not canonical_roles.issubset(existing):
        context_pack["key_personas"] = sorted(canonical_roles | existing)
```

### Exit Criteria
- [ ] AF active mode cannot change canonical domain
- [ ] `context_pack.key_personas` always contains the canonical role set
- [ ] Drift is visible in trace/logs instead of being silent

---

## Phase 3 — Business Analyst Persona Enforcement 👤

**Goal**: Stop wrong personas from entering stories.

### Implementation Status

| Item | File | Status |
|---|---|---|
| BA round-robins across roles | `maf/agents/business_analyst.py` | ✅ Exists — but polluted role set causes polluted stories |
| Journey → allowed_personas mapping | `maf/agents/business_analyst.py` | ❌ No journey-level persona whitelisting |
| BA story persona validation before acceptance | `maf/agents/business_analyst.py` | ❌ Missing |
| Title/journey/persona contradiction check | `maf/agents/business_analyst.py` | ❌ Missing |
| `normalize_guard.py` uses `state.rich_roles` in allowed set | `maf/agents/normalize_guard.py` | ✅ Fixed 2026-03-07 |

### Resolution Order (v2 — important)

When validating a story persona, resolve in **this priority order** — do not skip straight to alias:

1. **Exact match against `brief.roles`** (the user's declared role set) → accept as-is
2. **Explicit alias map** (`ROLE_ALIAS_MAP` from Phase 4) → remap and log
3. **Reject** — no silent ontology/catalog fallback

> The brief carries the intended actors. Downstream artifacts drift because catalog roles currently remain acceptable by default. Enforcing brief-first prevents ontology catalog roles from silently winning.

### What to Build

```python
# maf/agents/business_analyst.py

JOURNEY_PERSONA_MAP = {
    "care_coordinator_manage_patient_schedule": ["Care Coordinator", "Admin"],
    "billing_generate_invoice":                 ["Admin"],
    "telemedicine_":                            ["Doctor", "Patient", "Nurse", "Care Coordinator"],
}

def _resolve_persona(raw: str, brief_roles: set[str], alias_map: dict[str, str]) -> str | None:
    """Resolution order: brief exact → alias map → reject."""
    # 1. Exact match against brief role set
    if raw in brief_roles:
        return raw
    # 2. Alias map (case-insensitive)
    aliased = alias_map.get(raw.lower().strip())
    if aliased and aliased in brief_roles:
        logger.info("persona_alias_applied: '%s' -> '%s'", raw, aliased)
        return aliased
    # 3. Reject — no catalog fallback
    logger.warning("persona_rejected_not_in_brief_or_alias: '%s'", raw)
    return None

def _validate_story_persona(story: dict, brief_roles: set[str], alias_map: dict[str, str]) -> dict | None:
    persona = story.get("persona", "")
    resolved = _resolve_persona(persona, brief_roles, alias_map)
    if resolved is None:
        return None  # drop story — persona cannot be resolved
    story = {**story, "persona": resolved}
    # Contradiction check: journey expectation vs resolved persona
    journey = story.get("journey_id", "")
    journey_allowed = JOURNEY_PERSONA_MAP.get(journey)
    if journey_allowed and resolved not in journey_allowed:
        logger.warning("story_journey_persona_conflict: journey=%s persona=%s allowed=%s",
                       journey, resolved, journey_allowed)
    return story
```

### Exit Criteria
- [ ] No story persona outside canonical role set
- [ ] No title/journey/persona contradiction
- [ ] No `Clerk`, `Staff`, or `Billing Operator` unless explicitly alias-mapped
- [ ] Persona resolution order is auditable in logs (brief exact / alias / reject)

---

## Phase 4 — Role Alias Policy, Not Silent Drift 🗂️

**Goal**: Allow business-friendly names only through explicit mapping.

### Implementation Status

| Item | File | Status |
|---|---|---|
| Synonym map in normalize_guard | `maf/agents/normalize_guard.py` | ⚠️ Exists but allows silent first-catalog-role fallback |
| Explicit ROLE_ALIAS_MAP | Anywhere | ❌ No single authoritative alias table |
| Alias normalization visible in logs | `maf/agents/normalize_guard.py` | ❌ Silent currently |

### What to Build

```python
# maf/agents/normalize_guard.py  (or a new maf/role_policy.py)

ROLE_ALIAS_MAP: dict[str, str] = {
    "billing operator": "Admin",
    "staff":            "Admin",
    "compliance officer": "Auditor",
    "clerk":            "Admin",
}

def normalize_role(raw: str, allowed: set[str]) -> str | None:
    normalized = ROLE_ALIAS_MAP.get(raw.lower().strip())
    if normalized:
        logger.info("role_alias_applied: '%s' -> '%s'", raw, normalized)
        return normalized
    if raw in allowed:
        return raw
    logger.warning("role_not_allowed_and_no_alias: '%s'", raw)
    return None  # reject — no silent fallback
```

### Exit Criteria
- [ ] Every non-brief persona explained by one explicit alias entry
- [ ] Role normalization is deterministic and auditable
- [ ] No "first catalog role" fallback

---

## Phase 5 — UIUX Role and Screen Governance 🖥️

**Goal**: Make UIUX consume corrected role/domain state and stop inventing invalid permissions.

### Implementation Status

| Item | File | Status |
|---|---|---|
| UIUX uses canonical roles from state | `maf/agents/uiux_agent.py` | ❌ Inherits from context_pack which may still have drift |
| ScreenSpec carries `screen_id`, `derived_from_story_ids`, `derived_from_personas`, `permissions_required` | `maf/agents/uiux_agent.py` | ⚠️ Partial — `screen_id` exists but not always exported visibly |
| Missing telehealth/RPM screens | `maf/agents/uiux_agent.py` | ❌ Device provisioning, RPM alert dashboard, care coordinator triage missing |
| UIUX markdown export shows ID structure | `composer/uiux_spec.py` | ⚠️ Partial |

### What to Build

```python
# maf/agents/uiux_agent.py
# After receiving state from runner, validate permissions against allowed roles
allowed = set(state.get("rich_roles") or [])
for screen in uiux_pack.screens:
    for perm_role in screen.permissions_required:
        if perm_role not in allowed and perm_role not in ROLE_ALIAS_MAP:
            logger.warning("uiux_invalid_permission_role: screen=%s role=%s", screen.screen_id, perm_role)
```

### Exit Criteria
- [ ] No UIUX permission refers to unauthorized role vocabulary
- [ ] Every screen has valid story links and role links
- [ ] UIUX spec visibly shows the ID-driven structure

---

## Phase 6 — LeadDev Propagation and API Role Integrity ⚙️

**Goal**: Ensure APIs and tasks inherit the corrected ontology, not legacy vocabulary.

### Implementation Status

| Item | File | Status |
|---|---|---|
| Endpoint authz roles validated against canonical set | `maf/agents/leaddev_agent.py` | ❌ Roles like `Billing Operator`, `Compliance Officer` pass through |
| `resolve_domain` aliases in leaddev_domains | `maf/agents/leaddev_domains.py` | ⚠️ Has alias map but maps to broader `education` etc., diverging from DDA |
| Endpoint provenance (`derived_from_story_ids`, `derived_from_screen_ids`) | `maf/agents/leaddev_agent.py` | ⚠️ Partial |
| Task scope distinction (feature tasks vs infra tasks) | `maf/agents/leaddev_agent.py` | ⚠️ Exists but not always consistently tagged |

### What to Build

```python
# maf/agents/leaddev_agent.py
def _validate_endpoint_roles(endpoint: dict, allowed: set[str]) -> list[str]:
    bad = [r for r in endpoint.get("authz_roles", []) if r not in allowed and r not in ROLE_ALIAS_MAP]
    if bad:
        logger.warning("endpoint_authz_role_not_allowed: endpoint=%s roles=%s", endpoint.get("endpoint_id"), bad)
    return [r for r in endpoint.get("authz_roles", []) if r not in bad]
```

### Exit Criteria
- [ ] No endpoint authz role outside allowed set
- [ ] No task linked broadly without `task_scope` explanation
- [ ] Endpoint provenance is preserved

---

## Phase 7A — Early Validator Hard Gates (Role + Domain) 🧪

**Goal**: Make the system fail loudly on persona/domain drift as soon as Phases 1–4 land. Do not wait for UIUX/LeadDev to be hardened.

> **Timing**: Implement immediately after Phase 4. These checks are cheap to add and give you protection while you refactor upstream layers.

### Implementation Status

| Item | File | Status |
|---|---|---|
| Global downgrade mechanism for high-severity gaps | `maf/runner.py` `_decide_after_validate()` | ✅ Exists — extend for role/domain violations |
| `persona_not_in_allowed_roles` rule | `validate/cross_checks.py` | ❌ Missing |
| `endpoint_authz_role_not_allowed` rule | `validate/cross_checks.py` | ❌ Missing |
| `uiux_permission_role_not_allowed` rule | `validate/cross_checks.py` | ❌ Missing |
| `context_pack_domain_mismatch` rule | `validate/cross_checks.py` | ❌ Missing |

### What to Build

```python
# validate/cross_checks.py — 7A: early persona/domain gates

def check_persona_governance(state: dict, allowed_roles: set[str]) -> list[dict]:
    violations = []
    for s in (state.get("stories") or []):
        persona = s.get("persona", "")
        if persona and persona not in allowed_roles:
            violations.append({
                "rule": "persona_not_in_allowed_roles",
                "severity": "high",
                "story_id": s.get("id"),
                "persona": persona,
                "allowed": sorted(allowed_roles),
            })
    return violations

def check_domain_consistency(state: dict) -> list[dict]:
    canonical = state.get("domain_id")
    cp_domain = (state.get("context_pack") or {}).get("domain")
    if canonical and cp_domain and cp_domain != canonical:
        return [{"rule": "context_pack_domain_mismatch", "severity": "high",
                 "canonical": canonical, "context_pack": cp_domain}]
    return []

def check_endpoint_roles(state: dict, allowed_roles: set[str]) -> list[dict]:
    violations = []
    for ep in ((state.get("dev_plan") or {}).get("endpoints") or []):
        for role in (ep.get("authz_roles") or []):
            if role not in allowed_roles:
                violations.append({"rule": "endpoint_authz_role_not_allowed",
                                    "severity": "high",
                                    "endpoint_id": ep.get("endpoint_id"), "role": role})
    return violations

def check_uiux_roles(state: dict, allowed_roles: set[str]) -> list[dict]:
    violations = []
    for screen in ((state.get("uiux_pack") or {}).get("screens") or []):
        for role in (screen.get("permissions_required") or []):
            if role not in allowed_roles:
                violations.append({"rule": "uiux_permission_role_not_allowed",
                                    "severity": "medium",
                                    "screen_id": screen.get("screen_id"), "role": role})
    return violations
```

### Routing Rule
Any `high` domain/persona violation → force `warn` in `_decide_after_validate()`.  
Strict mode: repeated violations across iterations → force `fail`.

### Exit Criteria
- [ ] Validator cannot return clean pass on major persona/domain drift
- [ ] Violations show clear IDs and messages

---

## Phase 7B — Late Validator Gates (Traceability + Story/Journey Conflict) 🧪

**Goal**: Add deeper cross-artifact consistency checks once upstream governance (Phases 5–6) and traceability repair (Phase 8) are in place.

> **Timing**: Implement after Phase 8 (traceability join repair). These checks depend on join keys being already normalized.

### Implementation Status

| Item | File | Status |
|---|---|---|
| `story_journey_persona_conflict` rule | `validate/cross_checks.py` | ❌ Missing |
| `traceability_zero_links_despite_endpoints` rule | `validate/cross_checks.py` | ❌ Missing |

### What to Build

```python
# validate/cross_checks.py — 7B: late traceability/journey checks

def check_story_journey_persona_conflicts(state: dict) -> list[dict]:
    """Flag stories where persona and journey_id are contradictory."""
    violations = []
    for s in (state.get("stories") or []):
        journey = s.get("journey_id", "")
        persona = s.get("persona", "")
        allowed = JOURNEY_PERSONA_MAP.get(journey)
        if allowed and persona not in allowed:
            violations.append({"rule": "story_journey_persona_conflict",
                                "severity": "medium",
                                "story_id": s.get("id"),
                                "journey_id": journey, "persona": persona,
                                "expected_one_of": allowed})
    return violations

def check_traceability_link_health(state: dict, trace_rows: list) -> list[dict]:
    """Fail silently-broken traceability exports."""
    violations = []
    endpoints = ((state.get("dev_plan") or {}).get("endpoints") or [])
    if endpoints and not any(r.get("endpoint_id") for r in trace_rows):
        violations.append({"rule": "traceability_zero_endpoint_links_despite_endpoints_present",
                           "severity": "high"})
    stories = state.get("stories") or []
    if stories and not any(r.get("story_id") for r in trace_rows):
        violations.append({"rule": "traceability_zero_story_links_despite_stories_present",
                           "severity": "high"})
    return violations
```

### Exit Criteria
- [ ] Story/journey/persona contradictions are flagged with severity
- [ ] Zero-link traceability exports produce visible validator errors

---

## Phase 8 — Composer and Traceability Join Repair 🔗

**Goal**: Trace the correct actors, ensure joins work, and ensure human-readable exports reflect the same IDs/roles as the machine-join layer.

### Implementation Status

| Item | File | Status |
|---|---|---|
| Join key normalization before composing | `composer/traceability.py` | ❌ Story/screen/endpoint IDs not normalized before join |
| Assertion: if dev_plan has endpoints but trace finds 0 linked | `composer/traceability.py` | ❌ Missing |
| `traceability_summary.json` counts validated against CSV rows | `composer/traceability.py` | ❌ Missing |
| `tool_compose_bundle` composer dispatch | `maf/tools/compose.py` | ✅ Bundle generation present |
| Manifest + checksum generation | `composer/__init__.py` | ✅ Present |
| Structured JSON IDs match exported markdown specs | `composer/srs.py`, `composer/uiux_spec.py`, `composer/api_spec.py` | ❌ Not verified — markdown exports can look clean while machine layer has broken links |

### What to Build

```python
# composer/traceability.py

def _normalize_id(raw: str) -> str:
    return str(raw or "").strip().lower().replace(" ", "_")

def assert_trace_health(trace_rows: list, dev_plan: dict) -> list[str]:
    warnings = []
    endpoints = dev_plan.get("endpoints") or []
    linked = [r for r in trace_rows if r.get("endpoint_id")]
    if endpoints and not linked:
        warnings.append("traceability_zero_endpoint_links_despite_endpoints_present")
    stories = dev_plan.get("stories") or []
    story_linked = [r for r in trace_rows if r.get("story_id")]
    if stories and not story_linked:
        warnings.append("traceability_zero_story_links_despite_stories_present")
    return warnings


# composer/srs.py / uiux_spec.py / api_spec.py — parity check
def assert_spec_parity(json_artifact: dict, markdown_text: str, id_field: str) -> list[str]:
    """
    Ensure every canonical ID present in the JSON artifact is visible in the
    markdown export. Catches the case where markdown looks clean but machine
    join layer has missing/different IDs.
    """
    warnings = []
    for item in (json_artifact.get("items") or []):
        item_id = str(item.get(id_field) or "")
        if item_id and item_id not in markdown_text:
            warnings.append(f"spec_parity_missing_id: {id_field}={item_id} not in markdown export")
    return warnings
```

### Acceptance Check (Parity)
For each exported spec file, verify:

| Spec file | JSON source | Key IDs to verify |
|---|---|---|
| `stories.md` | `state.stories` | `story.id` |
| `uiux_spec.md` | `uiux_pack.screens` | `screen_id` |
| `api_spec.md` | `dev_plan.endpoints` | `endpoint_id` |
| `devplan_spec.md` | `dev_plan.tasks` | `task_id` |

> Human-readable docs should not look better than the machine-join layer. If markdown exports look clean but JSON artifacts have broken/missing IDs, the export pipeline is masking problems.

### Exit Criteria
- [ ] Traceability stats match actual joined rows
- [ ] Zero-link runs are visibly broken, not quietly exported
- [ ] Every canonical ID in JSON artifacts appears in the corresponding markdown export

---

## Phase 9 — RAG Domain Filter Consistency 🧠

**Goal**: Stop domain alias/filter mismatches from silently damaging retrieval.

### Implementation Status

| Item | File | Status |
|---|---|---|
| Alias fallback in `RagIndexLoader.search()` | `rag/index.py` | ⚠️ Alias resolves local `domain` variable but `filters.domain` stays stale |
| Effective domain logged in trace | `rag/index.py` | ❌ Missing |

### What to Build

```python
# rag/index.py — RagIndexLoader.search()
# After alias resolution:
effective_domain = DOMAIN_ALIAS.get(domain, domain)
if effective_domain != domain:
    logger.info("rag_domain_alias_applied: '%s' -> '%s'", domain, effective_domain)
# Update filters to use the resolved domain so _passes_filters sees the same value
if filters:
    filters = filters.model_copy(update={"domain": effective_domain})
```

### Exit Criteria
- [ ] Alias fallback still returns hits when corpus exists
- [ ] RAG traces show the effective domain actually used

---

## Phase 10 — Acceptance, Regression, and AF-Parity Testing ✅

**Goal**: Prove the fixes are real.

### Test Matrix

| Test | Native | AF Active |
|---|---|---|
| Same brief run × 3 | domain_id stable? | domain_id stable? |
| Role set | matches brief.roles? | canonical not overwritten? |
| Story personas | no unauthorized personas? | same as native? |
| UI permissions | canonical roles only? | same? |
| Endpoint authz roles | canonical roles only? | same? |
| Validator status | hard gate fires on drift? | same? |
| Traceability counts | internally consistent? | same? |

### Evidence to Keep
- One baseline bad run (before fixes)
- One fixed run (after phases 1–9)
- Comparison note showing: removed invalid personas, improved role consistency, improved validator behavior, improved traceability integrity

### Must-Pass Checks
- [ ] No unexpected personas in stories
- [ ] No unexpected roles in UIUX/API
- [ ] Same canonical domain every run
- [ ] AF active cannot overwrite canonical domain/persona state
- [ ] Non-empty RAG hits when corpus exists
- [ ] Traceability export counts are internally consistent

---

## Recommended Implementation Order (v2)

| Priority | Work | Rationale |
|---|---|---|
| **Do first** | Phase 1 — `state.domain_id` + router canonicalization + strict `domain_hint` | DDA must be single source of truth before anything else |
| **Do first** | Phase 2 — AF reconciliation guard after SYSTEM_ANALYZE | Blocks context drift at the earliest opportunity |
| **Do first** | Phase 3 — BA journey/persona whitelist + brief-role-first resolution | Stops wrong actors entering stories |
| **Do first** | Phase 4 — Single authoritative `ROLE_ALIAS_MAP` + remove silent fallback | Deterministic and auditable persona resolution |
| **Immediately after** | Phase 7A — Validator hard gates (persona / domain / UI / endpoint roles) | Land as soon as Phases 1–4 are done — gives early protection while upstream refactor continues |
| **Immediately after** | Phase 5 — UIUX permission role validation + screen ID visibility | Consume the corrected role state |
| **Immediately after** | Phase 6 — LeadDev endpoint authz validation + provenance | Inherit corrected ontology |
| **Then** | Phase 8 — Traceability join normalization + zero-link assertions + spec parity | Stabilize export layer after upstream governance is clean |
| **Then** | Phase 7B — Story/journey/persona conflict + traceability link health checks | Depends on normalized join keys from Phase 8 |
| **Parallel small fix** | Phase 9 — RAG `filters.domain` update after alias resolution | Independent correctness bug, can land any time |
| **Final** | Phase 10 — Regression + AF parity testing | Prove fixes are real with baseline bad run vs fixed run |

> ⚠️ **Do not jump into traceability or UI polishing before Phases 1–4 + 7A.**  
> Tracing wrong actors more accurately is not progress. Fix the actors/domain first, then immediately gate the validator.

---

## Key Files Quick Reference

| Phase | Primary Files |
|---|---|
| 1 | `apps/api/dda/detector.py`, `apps/api/dda/models.py`, `apps/api/maf/runner.py`, `apps/api/routers/maf.py` |
| 2 | `apps/api/maf/runner.py`, `apps/api/maf/agents/system_analyst.py` |
| 3 | `apps/api/maf/agents/business_analyst.py`, `apps/api/af/agents/business_analyst.py`, `apps/api/maf/agents/normalize_guard.py` |
| 4 | `apps/api/maf/agents/normalize_guard.py` (or new `maf/role_policy.py`) |
| 5 | `apps/api/maf/agents/uiux_agent.py`, `apps/api/af/agents/uiux_agent.py`, `apps/api/composer/uiux_spec.py` |
| 6 | `apps/api/maf/agents/leaddev_agent.py`, `apps/api/af/agents/leaddev_agent.py` |
| 7A | `apps/api/validate/cross_checks.py`, `apps/api/maf/runner.py` (routing rule) |
| 7B | `apps/api/validate/cross_checks.py` (story/journey conflict + traceability health) |
| 8 | `apps/api/composer/traceability.py`, `apps/api/maf/tools/compose.py`, `apps/api/composer/srs.py`, `apps/api/composer/uiux_spec.py`, `apps/api/composer/api_spec.py` |
| 9 | `apps/api/rag/index.py` |
| 10 | `apps/api/tests/` |

---

## Legend

| Symbol | Meaning |
|---|---|
| ✅ | Already implemented |
| ⚠️ | Partially implemented or has known gaps |
| ❌ | Not yet implemented — needs to be built |
