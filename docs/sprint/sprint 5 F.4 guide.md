# Sprint 5F.4 - AF Story Polish and Capability Actor Cleanup

## Sprint Execution Status (Updated 2026-04-25)

- AF title sanitation pass: complete
- Flow-based persona selection for capability fallback stories: complete
- Unconditional generic value repair: complete
- AF story polish summary in `af_status`: complete
- Runner source selection logic: unchanged

## Goal

Improve selected AF story readability and operational realism after normalization by fixing awkward titles, actor mismatches in capability fallback stories, and generic business values.

## Contract

- Story title format is normalized to `{Persona} {Action} {Business Object}`.
- Duplicate persona tokens and repeated title fragments are removed.
- `story.persona`, title prefix, and `As a <persona>` in story text are aligned.
- Capability fallback stories use flow-based actor defaults and only fall back to journey persona mapping when no flow rule matches.
- Generic business value phrases are repaired even when story specificity score is already above threshold.

## Verification

- `apps/api/tests/sprint5f`: 41 passed
- `apps/api/tests/sprint5e`: 11 passed
- `apps/api/tests/sprint5d`: 9 passed
- `apps/api/tests/sprint5c`: 13 passed
