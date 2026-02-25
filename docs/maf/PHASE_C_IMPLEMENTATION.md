# Phase C — AF Agents Migration (Implemented)

**Scope**: Introduces **AF-backed agent wrappers** (behavior-preserving by default) that can run inside existing MAF workflow nodes under an explicit mode switch.

**Default behavior**: unchanged unless `AF_AGENTS_MODE` is set to `shadow` or `active`.

**Locked constraints (must remain true)**

- `workflow.py` remains the outer workflow authority.
- AF runs inside nodes only; it does not own workflow transitions.
- DB tables remain the source of truth.
- Bundle pipeline remains canonical (`manifest.json`, `checksums.txt`, `bundle.zip`).
- Naming: project orchestrator is **MAF**, Microsoft framework is **AF**.

---

## What changed (Phase C)

### 1) New env toggles

Added in [apps/api/af/config.py](../../apps/api/af/config.py):

- `AF_AGENTS_MODE=native|shadow|active` (default: `native`)
  - `native`: run only existing MAF agents (canonical output)
  - `shadow`: run native + AF agent; AF traces emitted, but **native output stays canonical**
  - `active`: run native + AF agent; **AF output becomes canonical** when valid
- `AF_SESSION_ENABLED=0|1` (default: `0`)
  - scaffold only; Phase C does not depend on sessions

### 2) AF agent boundary

Created boundary package:

- [apps/api/af/agents/](../../apps/api/af/agents/)
  - [apps/api/af/agents/base.py](../../apps/api/af/agents/base.py): shared runner + tracing
  - [apps/api/af/agents/system_analyst.py](../../apps/api/af/agents/system_analyst.py): pilot agent wrapper
  - [apps/api/af/agents/business_analyst.py](../../apps/api/af/agents/business_analyst.py): second pilot agent wrapper
  - [apps/api/af/agents/uiux_agent.py](../../apps/api/af/agents/uiux_agent.py): UIUX agent wrapper
  - [apps/api/af/agents/leaddev_agent.py](../../apps/api/af/agents/leaddev_agent.py): LeadDev agent wrapper
  - [apps/api/af/agents/validator_agent.py](../../apps/api/af/agents/validator_agent.py): Validator agent wrapper
  - [apps/api/af/agents/gap_agent.py](../../apps/api/af/agents/gap_agent.py): Gap agent wrapper

### 3) Shared AF agent runner + tracing (`af.agent_*`)

Implemented in [apps/api/af/agents/base.py](../../apps/api/af/agents/base.py):

- Emits trace events:
  - `af.agent_started`
  - `af.agent_completed`
  - `af.agent_failed`
- Trace payload includes:
  - `node_id`, `agent`, `args_sha256`
  - allowlisted tool count + tool names (capped)
  - `result_sha256` (completed)
  - `usage` + `latency_ms` (best-effort)

Hashing uses canonical JSON serialization:

- `args_sha256 = sha256(canonical_json(args))`
- `result_sha256 = sha256(canonical_json(output))`

### 4) AF runtime support (safe deterministic path)

Updated [apps/api/af/runtime.py](../../apps/api/af/runtime.py):

- Adds a deterministic “fixed response” client path (`forced_response_text`) used by Phase C pilots to preserve determinism and keep tests stable.
- Keeps optional provider-based execution as best-effort (not required for Phase C tests).

### 5) Node migrations (System Analyst + Business Analyst + UIUX + LeadDev + Validator + Gap)

Wired in [apps/api/maf/runner.py](../../apps/api/maf/runner.py):

- **System_Analyze**
  - Always runs native `run_system_analyst_agent(...)`
  - If `AF_AGENTS_MODE in {shadow, active}`: also runs `run_system_analyst_agent_af(...)`
  - If `active`: AF output becomes canonical `context_pack`
- **Business_Analyze**
  - Always runs native `run_business_analyst_agent(...)`
  - If `AF_AGENTS_MODE in {shadow, active}`: also runs `run_business_analyst_agent_af(...)`
  - If `active`: AF output becomes canonical `stories`

- **UIUX_Design**
  - Always runs native `run_uiux_agent(...)`
  - If `AF_AGENTS_MODE in {shadow, active}`: also runs `run_uiux_agent_af(...)`
  - If `active`: AF output becomes canonical `uiux_pack`

- **LeadDev_Plan**
  - Always runs native `run_leaddev_agent(...)`
  - If `AF_AGENTS_MODE in {shadow, active}`: also runs `run_leaddev_agent_af(...)`
  - If `active`: AF output becomes canonical `dev_plan`

- **Validate**
  - Always runs native `run_validator_agent(...)`
  - If `AF_AGENTS_MODE in {shadow, active}`: also runs `run_validator_agent_af(...)`
  - If `active`: AF output becomes canonical `quality_report` + `gap_report`

- **Gap_Apply**
  - Always runs native `run_gap_agent(...)`
  - If `AF_AGENTS_MODE in {shadow, active}`: also runs `run_gap_agent_af(...)`
  - If `active`: AF output becomes canonical `stories`

Important: in `shadow`, the AF agent runs and emits `af.agent_*` traces, but the canonical state remains native.

---

## Verification

### Phase 10 parity tests (shadow semantics)

Added/updated Phase 10 tests:

- [apps/api/tests/phase10/test_phaseC_system_agent_shadow_parity.py](../../apps/api/tests/phase10/test_phaseC_system_agent_shadow_parity.py)
- [apps/api/tests/phase10/test_phaseC_business_agent_shadow_parity.py](../../apps/api/tests/phase10/test_phaseC_business_agent_shadow_parity.py)
- [apps/api/tests/phase10/test_phaseC_uiux_agent_shadow_parity.py](../../apps/api/tests/phase10/test_phaseC_uiux_agent_shadow_parity.py)
- [apps/api/tests/phase10/test_phaseC_leaddev_agent_shadow_parity.py](../../apps/api/tests/phase10/test_phaseC_leaddev_agent_shadow_parity.py)
- [apps/api/tests/phase10/test_phaseC_validator_agent_shadow_parity.py](../../apps/api/tests/phase10/test_phaseC_validator_agent_shadow_parity.py)
- [apps/api/tests/phase10/test_phaseC_gap_agent_shadow_parity.py](../../apps/api/tests/phase10/test_phaseC_gap_agent_shadow_parity.py)

These tests assert:

- In `shadow` mode, canonical outputs remain identical to `native`
- Both native `agent_*` traces and AF `af.agent_*` traces exist

### Run Phase 10

From repo root:

- `python -m pytest apps/api/tests/phase10 -q`

Or (when your shell cwd is `apps/`):

- `python -m pytest api/tests/phase10 -q`

---

## Notes / Next steps

- All MAF workflow nodes are now migrated to the Phase C `native|shadow|active` pattern.
- Session/thread mapping (`AF_SESSION_ENABLED=1`) is intentionally deferred until multiple agents are stable in `active` mode.
