# Sprint 2 Scorecard

Last updated: 2026-04-14
Scale: 0-5

## Scores

- Domain correctness (hospital benchmark): 5
- Journey correctness (hospital stress set): 4
- Role correctness (hospital role vocabulary): 5
- Rationale quality: 4
- Determinism: 5
- Trace clarity: 4
- Hospital benchmark fitness: 5
- Finance regression safety: 5
- Ecommerce regression safety: 5
- Downstream compatibility: 4

## Evidence Basis

- docs/debug/SPRINT2_MAIN_RUN_DEBUG.generated.json
- docs/debug/SPRINT2_HOSPITAL_DDA_SWEEP.generated.json
- docs/debug/SPRINT2_CROSS_DOMAIN.generated.json
- pytest tests/sprint2 -q -> 12 passed

## Notes

- Journey detection is materially improved for compliance/admin/follow-up cases.
- Some hospital journey choices still prefer legacy IDs (for example ipd/labs/opd) in specific briefs, which is acceptable and backward-compatible with existing tests/contracts.
- Cross-domain protection passed for finance and ecommerce briefs.
