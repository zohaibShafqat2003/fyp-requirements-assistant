# DDA Brief-First Implementation Plan

## Goal
Change DDA from **ontology-first** to **brief-first** for actor identity.

```
BEFORE:  domain → ontology roles → agents
AFTER:   domain → brief roles → agents   (ontology only enriches)
```

## Key Finding: What Already Exists

[RunState](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/state/contracts.py#641-701) in [contracts.py](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/state/contracts.py) already has:
- `rich_roles: list[str] | None` — but **never populated when V1 flat path is used**
- `domain_id: str | None` — correctly set at DDA_PREPARE

[RunState](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/state/contracts.py#641-701) does **not** have `allowed_roles` or `role_state` — we add those.

[BriefInput](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/models.py#36-59) in [dda/models.py](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/models.py) does **not** have a [roles](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/validate/cross_checks.py#383-403) field — we add it.

---

## Implementation Order

### Step 1 — [maf/state/contracts.py](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/state/contracts.py)

**Add `CanonicalRoleState` model** and two new fields to [RunState](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/state/contracts.py#641-701):

```python
# New model — add after RoutingState class (line ~629)
class CanonicalRoleState(BaseModel):
    model_config = {"extra": "forbid"}
    requested_roles: list[str] = []
    canonical_roles: list[str] = []
    alias_map_used: dict[str, str] = {}
    source: str = "ontology_fallback"  # "brief" | "brief+alias" | "ontology_fallback"
```

**Add to [RunState](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/state/contracts.py#641-701)** (line 641+, after [routing](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/runner.py#1144-1159) field):
```python
# Role governance (set at router, before DDA)
role_state:    CanonicalRoleState | None = None
allowed_roles: list[str] = Field(default_factory=list)
```

**Add to [RunStatePatch](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/state/contracts.py#703-734)** (line 703+):
```python
role_state:    CanonicalRoleState | None = None
allowed_roles: list[str] | None = None
```

---

### Step 2 — [dda/models.py](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/models.py)

**Add [roles](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/validate/cross_checks.py#383-403) to [BriefInput](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/models.py#36-59)** (after [domain_hint](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/routers/maf.py#80-93) field, line ~52):

```python
roles: list[str] = Field(
    default_factory=list,
    description="User-declared actor roles from the brief (e.g. ['Admin', 'Doctor', 'Nurse'])",
)
```

---

### Step 3 — [routers/maf.py](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/routers/maf.py)

**Add role canonicalizer** (after [_normalize_domain_hint()](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/routers/maf.py#80-93), line ~80):

```python
# Role alias map — maps ontology-style names to canonical brief-friendly names
_ROLE_ALIAS_MAP: dict[str, str] = {
    "compliance officer": "Auditor",
    "billing operator":   "Admin",
    "billing staff":      "Admin",
    "clerk":              "Admin",
    "staff":              "Admin",
    "it admin":           "Admin",
}

def _canonicalize_roles(raw_roles: list) -> dict:
    """Normalize and alias-map roles from the brief payload."""
    seen: set[str] = set()
    canonical: list[str] = []
    alias_used: dict[str, str] = {}

    for raw in (raw_roles or []):
        role = " ".join(str(raw or "").strip().split())
        if not role:
            continue
        low = role.lower()
        mapped = _ROLE_ALIAS_MAP.get(low, role)
        if mapped != role:
            alias_used[role] = mapped
        if mapped not in seen:
            seen.add(mapped)
            canonical.append(mapped)

    return {
        "requested_roles": list(raw_roles or []),
        "canonical_roles": canonical,
        "alias_map_used": alias_used,
        "source": "brief+alias" if alias_used else ("brief" if canonical else "ontology_fallback"),
    }
```

**In [maf_phase3_hello()](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/routers/maf.py#141-324)** — extract roles from ALL brief formats:

V1 flat path (line ~229), after building [brief](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/detector.py#98-144) from `extra`:
```python
brief["roles"] = list(extra.get("roles") or [])
brief["capabilities"] = list(extra.get("capabilities") or [])
```

V2 path (line ~191), after building [brief](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/detector.py#98-144) from `rich_brief`:
```python
brief["roles"] = list(rich_brief.get("roles") or [])
brief["capabilities"] = list(rich_brief.get("capabilities") or [])
```

**Pass role_state to runner** via `rich_brief` or a new kwarg — add `role_state` to the [run_with_maf()](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/runner.py#1424-4393) call:
```python
_role_state = _canonicalize_roles(brief.get("roles", []))
# Store on state before pipeline runs — runner reads this
await run_with_maf(
    run_id=run_id,
    session_id=session_id,
    brief=brief,
    rich_brief=rich_brief,
    role_state=_role_state,   # NEW
    settings=settings,
)
```

---

### Step 4 — [dda/factory.py](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/factory.py)

**Add helper for unknown roles** (after [_make_agent_id()](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/factory.py#86-95), line ~94):

```python
def _make_generic_agent(domain_id: str, role_name: str) -> AgentConfig:
    """Create a generic agent for roles not in the ontology catalog."""
    role_slug = re.sub(r"[^a-z0-9]+", "_", role_name.lower().strip()).strip("_")
    return AgentConfig(
        id=_make_agent_id(domain_id, role_slug),
        role=role_name,
        persona=f"Represents the {role_name} role in the {domain_id} system.",
        goals=[f"Fulfil {role_name} responsibilities within the {domain_id} domain."],
        guardrails=["Follow role-based access control and domain privacy policies."],
        kp_ids=[],
        tools=["rag.search"],
        triggers=["after_domain_detection", "before_ba_stories"],
        version=1,
    )
```

**Change [build_agents()](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/factory.py#715-748) signature** (line ~715):

```python
def build_agents(
    domain_pack: DomainPack,
    brief_roles: list[str] | None = None,
) -> list[AgentConfig]:
    """Build agents — brief-first when roles provided, ontology fallback otherwise."""
    domain_id = _domain_id_from_pack(domain_pack)

    if brief_roles:
        return _build_agents_from_brief_roles(domain_pack, domain_id, brief_roles)

    # Legacy path: ontology-first (no brief roles provided)
    if domain_id == "hospital":
        return _build_hospital_agents(domain_pack)
    if domain_id == "school":
        return _build_school_agents(domain_pack)
    if domain_id == "ecommerce":
        return _build_ecommerce_agents(domain_pack)
    return _build_generic_agents(domain_pack)
```

**Add `_build_agents_from_brief_roles()`** (new function before [build_agents()](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/factory.py#715-748)):

```python
# Lookup table: role name → ontology builder function
# Used for enrichment only — does NOT define the actor set
_HOSPITAL_ONTOLOGY_BUILDERS: dict[str, Callable] = {
    "patient":            _make_hospital_patient_agent,
    "doctor":             _make_hospital_doctor_agent,
    "clerk":              _make_hospital_clerk_agent,
    "staff":              _make_hospital_staff_agent,
    "lab technician":     _make_hospital_lab_technician_agent,
    "billing operator":   _make_hospital_billing_operator_agent,
    "pharmacist":         _make_hospital_pharmacist_agent,
    "compliance officer": _make_hospital_compliance_officer_agent,
}

def _build_agents_from_brief_roles(
    domain_pack: DomainPack,
    domain_id: str,
    brief_roles: list[str],
) -> list[AgentConfig]:
    """Build agents from user-declared brief roles (brief-first).
    
    Uses ontology for enrichment when role is known.
    Creates generic agent for unknown roles (e.g. Care Coordinator).
    """
    _ = load_ontology(domain_id, version=1)  # validate ontology exists
    agents: list[AgentConfig] = []

    for role_name in brief_roles:
        low = role_name.lower().strip()
        builder = _HOSPITAL_ONTOLOGY_BUILDERS.get(low) if domain_id == "hospital" else None

        if builder:
            agents.append(builder(domain_id))
        else:
            agents.append(_make_generic_agent(domain_id, role_name))

    return agents
```

**Update [prepare_agentkit()](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/factory.py#750-795)** (line ~750):

```python
def prepare_agentkit(
    brief: BriefInput,
    brief_roles: list[str] | None = None,
) -> AgentKit:
    domain_pack = detect_domain(brief)
    domain_id = _domain_id_from_pack(domain_pack)

    # Brief-first: use provided canonical roles; fall back to brief.roles; then ontology
    _roles = brief_roles or list(brief.roles or []) or None
    agents = build_agents(domain_pack, brief_roles=_roles)
    policies = _default_policies_for_domain(domain_id)

    agent_kit = AgentKit(
        domain_pack=domain_pack,
        agents=agents,
        policies=policies,
        routing_hints={"role_source": "brief" if _roles else "ontology"},
        version=1,
    )

    emit_trace({
        "type": "dda.agents.built",
        "domain": domain_id,
        "roles": [a.role for a in agents],
        "role_source": "brief" if _roles else "ontology",   # NEW field
        "agent_ids": [a.id for a in agents],
        "policy_count": len(policies),
        "version": 1,
    })

    return agent_kit
```

---

### Step 5 — `maf/tools/dda.py`

In [tool_dda_prepare()](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/runner.py#428-479), extract `brief.roles` and pass to [prepare_agentkit](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/dda/factory.py#750-795):

```python
brief_roles = [str(r).strip() for r in (brief.get("roles") or []) if str(r).strip()]
agent_kit = prepare_agentkit(brief_input, brief_roles=brief_roles or None)

# Write canonical roles to state immediately
state["rich_roles"] = brief_roles if brief_roles else [a["role"] for a in agent_kit.agents]
```

Also emit the `canonical_roles.resolved` trace before DDA build:
```python
emit_trace({
    "type": "canonical_roles.resolved",
    "requested_roles": brief_roles,
    "canonical_roles": brief_roles,
    "source": "brief" if brief_roles else "ontology_fallback",
})
```

---

### Step 6 — [maf/runner.py](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/runner.py)

**Accept `role_state` kwarg in [run_with_maf()](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/maf/runner.py#1424-4393):**
```python
async def run_with_maf(*, run_id, session_id, brief, rich_brief=None,
                       role_state=None, settings, db=None):
```

**After creating initial state, apply role_state:**
```python
if role_state:
    state = state.model_copy(update={
        "role_state": CanonicalRoleState(**role_state),
        "allowed_roles": role_state.get("canonical_roles", []),
    })
```

**After BUSINESS_ANALYZE node**, pass `allowed_personas` to BA:
```python
allowed = list(state.allowed_roles) if state.allowed_roles else None
stories = await run_business_analyst_agent(
    ...
    allowed_personas=allowed,
)
```

**After VALIDATE node**, call governance checks:
```python
from validate.cross_checks import run_governance_checks
allowed_set = set(state.allowed_roles) if state.allowed_roles else set()
if allowed_set:
    gov = run_governance_checks(
        state_dict=state.model_dump(),
        stories=state.stories or [],
        uiux_pack=state.uiux_pack.model_dump() if state.uiux_pack else None,
        dev_plan=state.dev_plan.model_dump() if state.dev_plan else None,
        allowed_roles=allowed_set,
    )
    if any(v.get("severity") == "high" for v in gov):
        logger.warning("governance_hard_gate: %d high violations", 
                       sum(1 for v in gov if v.get("severity") == "high"))
```

**DDA roles parity check** — after DDA_PREPARE:
```python
dda_roles = sorted(a["role"] for a in (state.agent_kit or {}).get("agents", []))
allowed_roles = sorted(state.allowed_roles or [])
if allowed_roles and dda_roles != allowed_roles:
    logger.warning("dda_agent_roles_not_equal_to_canonical_roles: dda=%s allowed=%s",
                   dda_roles, allowed_roles)
```

---

### Step 7 — Tests ([tests/test_dda_factory.py](file:///c:/Users/DELL/Documents/fyp-requirements-assistant/apps/api/tests/test_dda_factory.py))

Add 4 tests:

```python
def test_brief_roles_override_ontology():
    """Brief roles must replace ontology defaults entirely."""
    brief_roles = ["Admin", "Auditor", "Care Coordinator", "Doctor",
                   "IoT Device Technician", "Nurse", "Patient"]
    pack = DomainPack(domain_id="hospital", domain="Hospital Management",
                      confidence=0.9, rationale="test", version=1)
    agents = build_agents(pack, brief_roles=brief_roles)
    roles = {a.role for a in agents}
    assert roles == set(brief_roles)
    assert "Clerk" not in roles
    assert "Staff" not in roles
    assert "Billing Operator" not in roles

def test_legacy_ontology_fallback():
    """When no brief_roles, ontology path still works."""
    agents = build_agents(hospital_pack)
    assert {a.role for a in agents} == {
        "Patient", "Doctor", "Clerk", "Staff",
        "Lab Technician", "Billing Operator", "Pharmacist", "Compliance Officer"
    }

def test_unknown_role_preserved():
    """Unknown brief role → generic agent, not replaced with Staff."""
    agents = build_agents(hospital_pack, brief_roles=["Remote Device Supervisor"])
    assert agents[0].role == "Remote Device Supervisor"
    assert "Staff" not in {a.role for a in agents}

def test_known_role_gets_ontology_enrichment():
    """Known role like Doctor gets ontology persona/goals, not generic."""
    agents = build_agents(hospital_pack, brief_roles=["Doctor"])
    doc = agents[0]
    assert "doctor" in doc.persona.lower()
    assert len(doc.goals) > 0
```

---

## Verification

**Healthy terminal after fix:**
```
canonical_roles.resolved: source=brief  roles=['Admin','Auditor','Care Coordinator',...]
dda.agents.built: roles=['Admin','Auditor','Care Coordinator','Doctor','IoT Device Technician','Nurse','Patient']  role_source=brief
```

**Must NOT appear:**
```
dda.agents.built: roles=['Patient','Doctor','Clerk','Staff','Lab Technician',...]
persona_unresolved_no_fallback: 'Care Coordinator' not in allowed set
persona_unresolved_no_fallback: 'IoT Device Technician' not in allowed set
```
