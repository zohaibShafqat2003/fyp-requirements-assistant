# Sprint 0 Environment Freeze

Last updated: 2026-04-14

Use this exact profile for Sprint 0 and Sprint 1 baseline runs.

Source file:
- apps/api/.env.benchmark

Pinned values:
- USE_MAF=1
- MODEL_PROVIDER=gemini
- GEMINI_MODEL_ID=gemini-2.5-flash-lite
- LLM_TEMPERATURE=0.0
- ORCHESTRATOR_SEED=42
- AF_ENABLED=1
- AF_TOOLS_ENABLED=1
- AF_AGENTS_MODE=active
- AF_MOCK_MODE=0
- AF_MODEL_PROVIDER=gemini
- AF_MODEL_ID=gemini-2.5-flash-lite
- AF_SEED=42
- AF_TEMPERATURE=0.0
- MAF_STRICT_JSON=1
- MAF_MAX_ITERS=2
- MAF_MIN_QUALITY_DELTA=0.05
- MAF_RAG_K=8
- MAF_RAG_MODE=per_step
- AF_MAX_HISTORY_MESSAGES=18
- AF_HISTORY_KEEP_TAIL=8
- REPLAY_MODE=0 for normal runs
- REPLAY_MODE=1 for replay verification

Run policy:
- Do not change these values during baseline evaluation.
- If any value must change, create a new frozen profile file and a new golden run.
- Shadow mode exists but is not the Sprint 0 baseline. Baseline mode is AF_AGENTS_MODE=active.
