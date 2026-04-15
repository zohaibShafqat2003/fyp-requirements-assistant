# Sprint 3A Metadata Audit (Phase 1 Baseline)

Last updated: 2026-04-15

## Raw Files Audited

- `apps/api/rag/data/hospital/stories.jsonl`
- `apps/api/rag/data/finance/stories.jsonl`
- `apps/api/rag/data/ecommerce/stories.jsonl`

## Audit Method

- Deterministic sample: first 100 rows per domain (or all rows if < 100).
- Full-file metrics also computed for completeness and duplicate rates.
- Checked fields: `id`, `title`, `persona`, `journey`, `story/body`, `acceptance_criteria`, `source`, `tags`.

## Baseline Metrics (Full File)

| Domain | Rows | Persona Presence | Journey Presence | Story Presence | AC Presence | Source Presence |
|---|---:|---:|---:|---:|---:|---:|
| hospital | 547 | 100% | 100% | 100% | 100% | 100% |
| finance | 362 | 100% | 100% | 100% | 100% | 100% |
| ecommerce | 107 | 100% | 100% | 100% | 100% | 100% |

## Journey/Persona Diversity

| Domain | Unique Journey Values | Top Journey Values | Unique Persona Values | Top Persona Values |
|---|---:|---|---:|---|
| hospital | 1 | `clinical-care` (547) | 6 | Patient (107), Nurse (96), Healthcare Provider (92) |
| finance | 1 | `financial-services` (362) | 5 | Investor (81), Loan Officer (73), Bank Customer (72) |
| ecommerce | 10 | shopping (57), orders (12), search (12) | 5 | Store Owner (29), Vendor (24), Buyer (24) |

## Duplicate and Generic Signals

| Domain | Duplicate Title Rows | Duplicate Content Rows | Duplicate Title Groups | Generic Title Heuristic |
|---|---:|---:|---:|---:|
| hospital | 370 | 44 | 102 | 26.14% |
| finance | 266 | 33 | 42 | 1.66% |
| ecommerce | 3 | 2 | 3 | 0.00% |

## Repetitive Title Examples

Hospital examples:
- Medical Information Processing for Care Improvement (12)
- Health Data Management for Care Improvement (12)
- Lab Report Generation to Reduce Errors (12)

Finance examples:
- Apply for Loan to Track Spending (21)
- Download Statements to Track Spending (15)
- Schedule Appointment to Improve Security (15)

Ecommerce examples (low duplicate volume):
- Strategic Inventory Search (2)
- Technical Specification Discovery (2)
- Secure Payment Settlement (2)

## Schema Observations

- All domains expose a consistent source schema with high field coverage.
- Common keys include: `domain`, `journey`, `persona`, `title`, `story`, `body`, `acceptance_criteria`, `tags`, `quality_tier`, `source`.
- `module` and `category` fields are not present in current raw records.

## Direct Answers To Phase 1 Questions

1. Does raw data already contain usable role information?
   - Yes. `persona` is present in all rows, but role values are broad and non-canonical in places (for example `Medical Staff`, `Healthcare Provider`, `Caregiver`, `Account Holder`).

2. Does raw data already contain usable journey information?
   - Partially. `journey` exists in all rows, but hospital and finance are over-collapsed to a single value each (`clinical-care`, `financial-services`). This is structurally present but semantically weak for retrieval differentiation.

3. Are titles too generic?
   - Yes, especially for hospital and finance. Repeated generic templates dominate many rows and reduce retrieval specificity.

4. Is duplication from source data or build logic?
   - Source data already contains substantial duplication (high duplicate title counts in raw JSONL), so duplication is not only a build artifact.

## Phase 1 Conclusion

- The issue is not missing fields; it is weak semantic quality:
  - over-generic journey values in hospital/finance,
  - non-canonical persona variants,
  - high duplicate/generic title density.
- Next phase should prioritize deterministic normalization and mapping quality, not just runtime retrieval tuning.
