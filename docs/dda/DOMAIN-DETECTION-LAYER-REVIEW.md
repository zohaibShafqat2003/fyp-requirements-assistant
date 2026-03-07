# Domain Detection Layer Review (MAF + DDA)

Date: 2026-03-05  
Last updated: 2026-03-07 — **Persona/actor override bug fixed** (see Problem F + Fix 6 below)

## Executive Summary

The domain detection layer is **useful and currently doing real work**, but there are consistency gaps that can make it appear unreliable.

- It correctly classifies brief text into domain intent (hospital/school/ecommerce) using deterministic keyword scoring.
- It provides early structure (domain, journey, ontology reference) that downstream steps depend on.
- However, domain values are represented in multiple forms (human label, slug, aliases), and some downstream nodes can effectively override or diverge from the original detected domain context.
- **User-selected actors/roles from the intake UI were previously silently discarded** — DDA factory only read `brief` fields and hardcoded catalog roles, overwriting any actors the user picked. This has been fixed.

Bottom line: **it helps**, but it is not yet a single-source-of-truth implementation.

---

## What the Domain Detection Layer Is Doing

Primary implementation:
- `apps/api/dda/detector.py`

Core behavior:
1. Normalizes brief text (lowercase + whitespace collapse).
2. Loads domain keyword catalog from `apps/api/dda/catalog/domain_catalog.yaml`.
3. Scores each domain by positive keyword hits and negative keyword penalties.
4. Picks highest-scoring domain.
5. Computes confidence from relative positive evidence.
6. Falls back to `hospital` when no positive evidence is found.
7. Applies `domain_hint` override when provided.
8. Detects journey for the final domain from `<domain>_journeys.yaml`.
9. Produces a `DomainPack` with:
   - `domain` (human-readable label)
   - `journey`
   - `ontology_ref` (e.g., `hospital-v1`)
   - `confidence`, `evidence`, `rationale`

It then emits trace event `dda.domain.detected`.

---

## End-to-End Flow: How It Works in the Pipeline

### 1) DDA classification + packing
- `detect_domain()` in `apps/api/dda/detector.py` builds `DomainPack`.
- `prepare_agentkit()` in `apps/api/dda/factory.py` uses `DomainPack` to derive agents, policies, and domain-specific configuration.

### 2) MAF state injection
- `apps/api/maf/tools/dda.py` wraps DDA and returns `domain_pack` + `agent_kit`.
- `apps/api/maf/runner.py` stores these into `RunState.domain_pack` and `RunState.agent_kit` at `DDA_Prepare`.
- **[Fixed 2026-03-07]** After `DDA_PREPARE`, any `state.rich_roles` (user-selected actors from the UI) not already in `agent_kit.agents` are injected as agent entries, so all downstream steps see the user's intended personas.

### 3) Downstream usage
- RAG path uses `_domain_id_from_domain_pack()` in `apps/api/maf/runner.py` (prefers `ontology_ref` prefix).
- System Analyst receives `domain_pack` and `agent_kit` (now including user roles) and produces `context_pack.key_personas`.
- Business Analyst uses `context_pack.key_personas` (from `agent_kit` roles) for story persona assignment.
- Normalize Guard (`apps/api/maf/agents/normalize_guard.py`) canonicalizes personas post-BA — now merges `state.rich_roles` into `allowed_personas` before clamping.
- Validator references `state.domain_pack.domain` + `ontology_ref`.

---

## How Prompt Domain Selection Interacts with the Domain Layer

This is the real runtime path when a user picks a domain in the prompt/intake UI.

### A) Prompt/UI capture (domain is required before generate)
- `apps/UI/src/lib/contracts/intakeSchemaV2.ts`
   - `canSubmit()` requires `!!intake.domain`.
- `apps/UI/src/components/intake/ExpertModeEditor.tsx`
   - Domain selector is explicitly marked **Domain (Required)**.

### B) Compiler output
- `apps/UI/src/lib/intake/compilerV2.ts`
   - `compileRichBrief()` writes:
      - `domain: intake.domain`
      - `domain_hint: intake.domain`
      - `roles: allRoles(intake.roles)` — merged from `roles.selected` + `roles.custom`, sorted and deduped

### C) API transport
- `packages/client/src/api.ts`
   - `startMafRun()` sends `POST /maf/hello` with body:
      - `{ "rich_brief": <RichBrief> }`
   - `rich_brief.roles` carries the full user actor list.

### D) Backend bridge to legacy brief
- `apps/api/routers/maf.py`
   - For V2 requests, server derives `brief` and sets:
      - `brief["domain_hint"] = rich_brief["domain"] or rich_brief["domain_hint"]`
   - `rich_brief.roles` is not copied into `brief` — it is preserved separately in `state.rich_roles`.

### E) DDA consumption
- `apps/api/dda/detector.py`
   - `detect_domain()` gives precedence to `brief.domain_hint` over keyword scoring.
   - So user selection in prompt window is a hard override path into final domain choice.

### F) Actor/role injection into agent_kit **[Fixed 2026-03-07]**
- `apps/api/maf/runner.py` (`DDA_PREPARE` step)
   - After DDA factory builds `agent_kit` from ontology catalog, runner now checks `state.rich_roles`.
   - Any user role not already present in `agent_kit.agents` is appended as a properly-shaped `AgentConfig`.
   - System Analyst then picks these up into `context_pack.key_personas` via `_roles_from_agent_kit()`.
   - Business Analyst generates stories round-robined across all roles (including user roles).
   - Normalize Guard's `allowed_personas` now includes `state.rich_roles`, so user actor names are never silently remapped to catalog defaults.

### Why this helps
- Prevents ambiguous auto-classification for short/generic briefs.
- Keeps run behavior stable because selected domain is injected deterministically.
- Improves user trust: output matches user-declared business context.
- **User-selected actors now flow through the full pipeline** without being silently replaced by ontology catalog roles.

### Important interaction caveat (current system)

The prompt layer and DDA layer do not use identical domain vocabularies:

- UI V2 domain ids: `healthcare | finance | ecommerce`
   - `apps/UI/src/lib/domainConfig.ts`
- DDA scoring catalog ids: `hospital | school | ecommerce`
   - `apps/api/dda/catalog/domain_catalog.yaml`

What this means in practice:
- If prompt sends `ecommerce`, it aligns directly.
- If prompt sends `healthcare` or `finance`, DDA still treats it as override, but:
   - `domain_cfg` may be missing in detector,
   - journey detection may skip,
   - downstream alias/fallback logic must compensate.

So prompt-domain selection **does help**, but today it also exposes a cross-layer canonicalization gap.

### Recommendation for prompt-domain UX
- Keep user domain selection (it is beneficial).
- Normalize selected UI domain to backend canonical id at the router boundary (single mapping table).
- Store both fields in state:
   - `domain_id` (canonical slug for logic)
   - `domain_label` (display text for UI/reports)

---

## How It Helps (Current Value)

1. **Deterministic domain routing**
   - Same brief gives stable domain decisions (rules-based, no LLM randomness).

2. **Early specialization**
   - Domain affects journeys, personas, and role maps before major generation steps.

3. **Ontology/RAG grounding**
   - `ontology_ref` enables canonical domain id extraction for retrieval and validation.

4. **Traceability**
   - Domain selection and scores are traced (`dda.domain.detected`), which is useful for debugging.

---

## Real Problems Observed (Including Overwrite/Drift Risks)

## A) Domain context can diverge between `domain_pack` and `context_pack`

Where:
- `apps/api/maf/runner.py` (`SYSTEM_ANALYZE` step)
- `apps/api/maf/agents/business_analyst.py`

What happens:
- In AF active mode, `context_pack` can be replaced by AF output.
- Business Analyst uses `context_pack.domain` (not `domain_pack.domain`) for story wording.

Risk:
- If AF output domain differs, downstream language and assumptions can drift from the original DDA detection.

Impact type:
- **Soft overwrite / semantic drift** (not always a hard crash, but inconsistent output semantics).

---

## B) Alias fallback in RAG search can return zero hits due to filter mismatch

Where:
- `apps/api/rag/index.py` in `RagIndexLoader.search()`

What happens:
- Code resolves unknown domain to alias domain (e.g., fallback to `hospital`) in local variable `domain`.
- But row filtering still checks `row["domain"] != filters.domain`.
- If `filters.domain` remains original (e.g., `ecommerce`) while effective search domain is aliased (`hospital`), hits can be filtered out.

Risk:
- Looks like domain detection failed, while the actual issue is domain filter inconsistency.

Impact type:
- **Hard quality issue** (silent retrieval degradation / empty RAG context).

---

## C) Domain label vs domain id mismatch across layers

Where:
- `apps/api/dda/models.py` (`DomainPack.domain` described as human-readable)
- `apps/api/maf/runner.py` (`_domain_id_from_domain_pack` fallback to first word)
- `apps/api/maf/agents/leaddev_domains.py` (`resolve_domain` aliases to broader canon like `education`)

What happens:
- Some components use label form (e.g., `School / Education`), others use slug (`school`), others map to alternate canon (`education`).

Risk:
- Cross-agent behavior differences for the same run.

Impact type:
- **Semantic inconsistency**.

---

## D) Observability mismatch for confidence when `domain_hint` override is used

Where:
- `apps/api/dda/detector.py`

What happens:
- Final `DomainPack.confidence` can be elevated when overridden (`max(detection.confidence, 0.9)`),
  but trace field `confidence` logs `detection.confidence` (pre-override).

Risk:
- Logs and returned payload disagree, making diagnosis harder.

Impact type:
- **Debugging/trace confusion**.

---

## E) Unknown `domain_hint` is accepted without strict validation

Where:
- `apps/api/dda/detector.py`

What happens:
- If caller supplies a non-empty unknown hint, it becomes final domain id, with `ontology_ref=<unknown>-v1`.

Risk:
- Later steps may fail or degrade due to unresolved ontology/journeys/indices.

Impact type:
- **Potential runtime fragility**.

---

## F) User-selected personas/actors silently overwritten by DDA catalog roles ✅ FIXED 2026-03-07

Where:
- `apps/api/maf/runner.py` (`DDA_PREPARE` step)
- `apps/api/maf/agents/normalize_guard.py` (`normalize_ba_output`)

What was happening:
- User selects actors (e.g. `Admin`, `Manager`) in the intake UI. These go into `RichBrief.roles` → `state.rich_roles`.
- `DDA_PREPARE` called the DDA factory with only `brief` (title/scope/constraints/domain_hint). `state.rich_roles` was **never read**.
- DDA factory hardcoded roles from the ontology catalog (e.g. `Patient/Doctor/Clerk` for hospital), completely replacing user selections.
- `context_pack.key_personas` came from `agent_kit` (catalog only), so System Analyst and Business Analyst never saw `Admin`.
- The normalize guard's `_resolve_persona` had `admin` in the synonym map pointing to `"admin"`, but the `allowed_personas` argument contained only catalog roles. Any story persona not in that set fell through to the **first catalog role** (e.g. `Patient`) — explaining "Clerk instead of Admin" bugs.

Fix applied:
1. **`runner.py` after `DDA_PREPARE`**: iterates `state.rich_roles`; any role not already in `agent_kit.agents` is appended as a full `AgentConfig` dict.
2. **`runner.py` before `normalize_ba_output`**: builds `_norm_allowed` by merging `context_pack.key_personas` and `state.rich_roles`. User roles are now treated as first-class allowed personas.

Impact type resolved:
- **Hard semantic error** (wrong actors in all generated stories) → **fixed**.

---

## Is the Layer Actually Helping Us?

Yes — **materially**.

Without this layer, the system loses deterministic domain grounding and becomes much more generic/noisy. The main issue is not that domain detection is useless; it is that **domain representation and ownership are fragmented across layers**.

Practical verdict:
- Domain detection itself: **valuable and necessary**.
- Current integration quality: **moderate** (works, but has drift/alias edge-case risks).

---

## Recommended Fixes (High Priority)

1. **Introduce single canonical field in state**
   - Add `state.domain_id` (slug only), set once at DDA step.
   - Keep `domain_pack.domain` as display label only.

2. **RAG filter consistency fix**
   - In `RagIndexLoader.search()`, after alias resolution, update the effective filter domain used by `_passes_filters`.

3. **Guard against context overwrite drift**
   - After AF active `SYSTEM_ANALYZE`, enforce `context_pack.domain` consistency with canonical `state.domain_id`.

4. **Validate `domain_hint` strictly**
   - Reject unknown hints early or map through explicit alias table.

5. **Align trace confidence with final output**
   - Emit both `raw_confidence` and `final_confidence` in `dda.domain.detected`.

6. ✅ **Inject `rich_roles` into `agent_kit` after `DDA_PREPARE`** — **DONE 2026-03-07**
   - `apps/api/maf/runner.py`: user actor selections from the UI flow into `agent_kit.agents` and `normalize_ba_output` allowed set.

---

## Suggested Acceptance Checks

1. Same brief run 3 times → same `domain_id`, same `ontology_ref`, same top-level domain in all downstream packs.
2. AF active mode cannot change canonical domain id.
3. Domain alias fallback still yields non-empty RAG hits when corpus exists.
4. Trace confidence fields match returned payload semantics.
5. Unknown `domain_hint` produces deterministic validation error.
6. ✅ User selects `Admin` in intake UI → generated stories contain `Admin` persona, not `Clerk` or `Patient`.
7. ✅ User selects a custom role not in any catalog → stories still use that exact role name without remapping.

---

## Final Assessment

The domain detection layer is **not redundant**; it is a core grounding mechanism. The current pain points are mainly from **state ownership and alias/filter inconsistencies**, not from the detector’s core scoring logic.
The persona/actor override bug (Problem F) has been resolved — user-selected actors now propagate correctly through `DDA_PREPARE` → System Analyst → Business Analyst → Normalize Guard. Remaining open items are the RAG filter alias gap (B), domain label/id mismatch (C), trace confidence mismatch (D), and unknown `domain_hint` validation (E).