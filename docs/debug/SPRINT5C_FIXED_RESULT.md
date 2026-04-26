# Sprint 5C Fixed Result

## Implementation Complete
Sprint 5C BA cleanup is implemented end-to-end.

## Core Changes
1. NFR separation + lint
- Added deterministic NFR detection and reroute in BA.
- Added `separate_nfr_candidates(...)`, `looks_like_nfr_story(...)`, journey validation/remap, and story lint checks.
- Added `derived_nfrs` support in MAF state contracts and runner merge/state emission.

2. AC quality improvements
- Introduced layered AC generation with:
  - journey-specific templates
  - persona refinement lines
  - shared controls (applied selectively)
- Added AC de-dup and generic-pattern limiter.
- Added fallback AC insertion to preserve minimum AC depth.

3. RAG diversity improvements
- Added per-story evidence selection (`select_story_rag_hits`) using journey/persona alignment and hit diversification.
- Reduced repeated evidence bundle reuse across unrelated stories.

4. Missing-flow coverage
- Added deterministic required slots for:
  - triage
  - bed allocation / inpatient placement
  - insurance claim handling
  - dispensing/substitution

5. AF parity hardening
- AF BA quality contract now includes explicit no-NFR-only-story rule and stronger story-quality constraints.
- AF path remains normalized/governed by same cleanup expectations as MAF.

## Validation
Test command:
`.\.venv\Scripts\python.exe -m pytest apps/api/tests/sprint5 apps/api/tests/sprint5c -q`

Result:
- `25 passed`
- `0 failed`

## Output Evidence Snapshot
- Story count: `20`
- Derived NFRs: `0` for hospital benchmark fixture
- Journey distribution: balanced (`2` each across `10` journeys)
- Persona governance: canonical-only, `8` personas represented
- AC diversity: `20` unique bundles
- RAG diversity: `9` unique evidence bundles
- Required hospital flow coverage: all present

## Sprint 5C Close Decision
Close criteria satisfied:
- no standalone NFR stories in `stories[]`
- allowed business journeys only
- improved AC diversity
- improved RAG diversity
- missing hospital-critical flows covered
- MAF/AF cleanup parity checks in place

