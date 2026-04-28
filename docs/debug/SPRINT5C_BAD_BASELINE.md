# Sprint 5C Bad Baseline

## Baseline Problems (Pre-Fix)
The BA output quality after Sprint 5B still showed four defects:

1. NFR leakage into `stories[]`
- standalone system-quality items appeared as stories (availability/performance style journeys).
- examples seen in baseline analysis:
  - `Hospital Admin Monitors System Availability`
  - `Doctor Assesses Patient Load Performance`

2. Acceptance criteria templating across unrelated journeys
- repeated compliance-heavy phrases dominated AC bundles:
  - `actor ID + UTC timestamp`
  - `403 unauthorized`
  - `reason code`
  - repeated audit logging phrasing

3. RAG concentration
- same evidence IDs were reused across unrelated story types.
- recurring concentration set observed in baseline review:
  - `US-C2-3127`
  - `US-C2-3063`
  - `US-C2-3388`

4. Missing hospital-critical coverage depth
- underrepresented flows vs SA benchmark scope:
  - emergency triage
  - bed allocation / inpatient placement
  - insurance claim handling
  - medication dispensing / substitution depth

## Baseline Risk
- BA stories looked structurally valid but had residual leakage/repetition patterns.
- downstream agents consumed stories, but quality signal was still weaker than target for reusable system-wide BA behavior.

