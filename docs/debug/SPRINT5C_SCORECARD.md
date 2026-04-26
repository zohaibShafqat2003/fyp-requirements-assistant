# Sprint 5C Scorecard

## Summary
Sprint 5C objective is met for BA cleanup in both implementation and tests.

## Before vs After
| Category | Before Sprint 5C | After Sprint 5C |
|---|---|---|
| NFR leakage in `stories[]` | Present | Removed (`derived_nfrs` path + lint/reroute) |
| Journey allowlist enforcement | Partial | Enforced via validation/remap/reroute |
| AC diversity | Repetitive across unrelated stories | Journey/persona-layered AC generation + dedupe guard |
| RAG diversity | Concentrated bundles | Per-story journey/persona selection + diversification |
| Missing hospital flows | Underrepresented | Guaranteed via required coverage slots |
| MAF/AF parity | Drift risk | AF guardrails aligned to MAF cleanup rules |
| Story grammar safety | Good but brittle in edge cases | Explicit lint + rewrite fallback |

## Measured Current Output Snapshot (Hospital Benchmark Fixture)
- stories: `20`
- derived_nfrs: `0`
- journey coverage: `10/10` with `2` stories per journey
- persona coverage: `8` canonical personas represented
- unique AC bundles: `20` (no dominant template collapse)
- unique RAG bundles: `9` (top bundle reused `5` times, not global lock-in)
- required flows present: triage, bed allocation/placement, insurance claim, dispensing/substitution

## Test Outcome
`.\.venv\Scripts\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5c -q`

Result: `25 passed`

