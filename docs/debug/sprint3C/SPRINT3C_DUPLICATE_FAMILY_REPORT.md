# Sprint 3C Duplicate Family Report

## Purpose
Track dominant families and capping behavior before/after Sprint 3C changes.

## Baseline (Current)
- Run ID: `61d68293-9516-4390-b01d-45c4d408c64c`
- Top-8 max title-family counts:
  - System_Analyze: 7
  - Business_Analyze: 7
  - UIUX_Design: 7
  - LeadDev_Plan: 5
  - Validate: 6

## Family Cap Policy
- Family key dimensions:
  - domain
  - journey
  - normalized business objective
  - normalized title stem
- Cap target: keep max 2-3 representatives per family.
- Preserve distinct subflows when evidence supports them:
  - new appointment
  - reschedule
  - cancel
  - walk-in
  - assign doctor
  - collect payment
  - confirm booking
  - record visit

## Quarantine Outputs
- `duplicates.near.jsonl`
- `quarantine.template_duplicates.jsonl`
- `duplicates.family_cap.jsonl`

## Phase E/F/G Implementation Status
- Phase E completed: near-dedupe now writes family-cap quarantine (`duplicates.family_cap.jsonl`) and dominance metrics.
- Phase F completed: split-by-domain now applies family-frequency quality pressure and writes `ranking_penalty`, `family_frequency`, and `quality_pressure_reasons`.
- Phase G completed: builder chunk representation now starts with `ORIGINAL TITLE` and `NORMALIZED TITLE` sections.

## Dedupe Metrics Added
- `family_cap_duplicates`
- `distinct_subflows_kept`
- `max_title_family_size_before_cap`
- `max_title_family_size_after_cap`

## Before/After Tracking (Fill)
| Metric | Before | After |
|---|---:|---:|
| Top family dominance (System) | 7/8 | 4/8 |
| Top family dominance (Business) | 7/8 | 6/8 |
| Top family dominance (UIUX) | 7/8 | 5/8 |
| Top family dominance (LeadDev) | 5/8 | 2/8 |
| Top family dominance (Validate) | 6/8 | 5/8 |
| Adjacent node overlap (BA vs UIUX) | 5 | 5 |

## Post-Phase-H Verification Snapshot
- Run ID (after): `5e6674e8-8feb-46bc-9d5c-5106967b996a`
- Runtime identity: `hospital/1.1.0/20260415-003625`
- Active manifest hash: `9d5bc3778da5aeb22452ca40fbf4df9a133ea7e5b43bfc4e56d6c292412d7099`
- Metrics artifact: `apps/api/rag/data/sprint3c_run_metrics_5e6674e8.json`

Additional overlap metrics:
- System vs Business: 5
- BA vs UIUX: 5
- UIUX vs LeadDev: 4
- LeadDev vs Validate: 3
