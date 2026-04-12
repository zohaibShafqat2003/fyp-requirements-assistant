# Requirements Coverage Universe - Implementation Plan

## Goal
Add a dedicated 3D requirements-first mode in Traceability that lets users quickly see requirement clusters, coverage health, and risk hotspots.

## Scope
- Add a new Traceability mode toggle: `Universe`.
- Render a dedicated Universe canvas separate from existing graph/chain/coverage views.
- Keep the feature requirements-centric (stories, requirements, NFR links), not architecture-centric.

## Delivered in This Change
- Added `Universe` to Traceability mode toggles.
- Added `CoverageUniverseView` scaffold in `TraceabilityPanel.tsx`.
- Added summary metrics:
  - Requirement Nodes
  - Coverage Gaps
  - NFR Links
- Added journey-based cluster visualization scaffold with coverage/risk indicators.

## Target UX
1. User opens Traceability.
2. User switches to `Universe` mode from the toolbar toggle.
3. User sees:
   - High-level coverage/risk metrics.
   - Clustered requirement groups by journey.
   - At-a-glance risk cues for clusters with gaps.

## Data Model Mapping
Universe node source is `StoryTrace`.

Per story (requirement node):
- Identity: `story.id`
- Display: `story.title` fallback `story.id`
- Cluster key: `story.journey` fallback `Other`
- Coverage dimensions:
  - UI linked if `screens.length > 0`
  - API linked if `apis.length > 0`
  - Model linked if `models.length > 0`
- Risk condition (initial): any missing coverage dimension
- NFR strength: `nfrs.length`

Per cluster (journey):
- `items.length` total requirement nodes
- `covered` fully covered nodes (UI+API+Model)
- `risky` at-risk nodes (missing one or more dimensions)
- `avgCoverage = covered / items`

## Technical Design (Phase Plan)

### Phase 1 - UI Scaffold (Done)
- Add `TraceView` union value `universe`.
- Add toolbar mode toggle button.
- Add `CoverageUniverseView` component and route rendering.
- Compute cluster and summary metrics from existing `filteredTraces`.

### Phase 2 - Real 3D Rendering
- Introduce `@react-three/fiber` and `@react-three/drei`.
- Replace 2D cluster placeholders with 3D entities:
  - Cluster = orbital system shell.
  - Story node = star/planet mesh.
  - NFR influence = glow intensity or orbit ring count.
- Add camera controls (manual only, no automatic zooming).

### Phase 3 - Interaction
- Hover node: show linked requirements and same-cluster neighbors.
- Select node: open right-side detail drawer with:
  - Story text
  - Coverage matrix (UI/API/Model)
  - Linked NFR controls
  - Gap reasons
- Add legend and filters:
  - Show only risky nodes
  - Show only under-covered clusters
  - NFR overlay toggle

### Phase 4 - Risk & Coverage Scoring
- Implement weighted coverage score:
  - Example: `score = 0.4*UI + 0.4*API + 0.2*Model`
- Implement risk score:
  - Missing dimensions
  - Missing NFR links
  - Optional confidence from extraction quality
- Visual encoding:
  - Color hue for coverage score
  - Pulse intensity for risk score

### Phase 5 - Performance & Robustness
- Memoize universe layout inputs.
- Use instanced meshes for high node counts.
- Debounce filter/search updates.
- Add loading/empty/error states.

## APIs / Utilities to Add
- `apps/UI/src/lib/buildCoverageUniverse.ts`
  - Input: `StoryTrace[]`
  - Output: universe graph model with clusters, nodes, scores, coordinates
- `apps/UI/src/types/traceability.ts`
  - Add universe node/cluster types

## Testing Plan
- Unit tests:
  - cluster grouping
  - score calculations
  - filtering behavior
- UI tests:
  - toggle switches to Universe mode
  - risk filter behavior
  - detail drawer on node select
- Regression checks:
  - existing Graph/Chain/Coverage modes unaffected

## Rollout Plan
1. Ship scaffold behind current toggle (already in place).
2. Add true 3D renderer behind feature flag.
3. Dogfood on medium-size datasets.
4. Optimize and remove flag.

## Risks & Mitigations
- Risk: visual clutter with many nodes.
  - Mitigation: cluster-level collapse, risk-only filters, LOD.
- Risk: expensive 3D render.
  - Mitigation: instancing, culling, memoized layouts.
- Risk: confusion vs existing graph view.
  - Mitigation: explicit copy: "Universe = coverage/risk overview".

## Success Criteria
- User can identify top 3 risky requirement clusters in under 10 seconds.
- Universe mode remains interactive for typical project sizes.
- No regressions in existing Traceability modes.
