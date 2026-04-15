# Sprint 3B Runtime Verification

## Baseline
- Run id: `b2218b2b-611a-4d61-bdd3-6278562dbe7f`
- Nodes checked:
  - `System_Analyze`
  - `Business_Analyze`
  - `UIUX_Design`
  - `LeadDev_Plan`
  - `Validate`

## Baseline Findings (Before Fix)
- Top-8 null journey count: 8 for all checked nodes.
- Top-8 null persona count: 8 for all checked nodes.
- Overlap between adjacent node pairs is elevated.

Node-level baseline snapshot:
- System_Analyze: hits=10, null_journey_top8=8, null_persona_top8=8
- Business_Analyze: hits=12, null_journey_top8=8, null_persona_top8=8
- UIUX_Design: hits=10, null_journey_top8=8, null_persona_top8=8
- LeadDev_Plan: hits=12, null_journey_top8=8, null_persona_top8=8
- Validate: hits=8, null_journey_top8=8, null_persona_top8=8

Top-8 overlap snapshot:
- System_Analyze vs Business_Analyze: 2
- Business_Analyze vs UIUX_Design: 5
- UIUX_Design vs LeadDev_Plan: 5
- LeadDev_Plan vs Validate: 6

## Endpoint Checklist
1. `GET /rag/ready`
2. `POST /rag/search` for hospital, finance, ecommerce
3. `GET /maf/debug/rag/{run_id}/{node_id}` for all target nodes

`/rag/search` request contract used in verification:

```json
{
  "query": "opd consultation",
  "k": 8,
  "filters": {
    "domain": "hospital"
  }
}
```

`/rag/search` control result (hospital):
- Returns non-null journey/persona in top hits (for example journey=`opd_consultation`, persona=`Doctor`/`Patient`/`Nurse`).
- Confirms core RAG search mapping is healthy.

## What to Capture for Each Node
- `hits_count`
- top-8 ids
- null `journey` count in top-8
- null `persona` count in top-8
- top title families and dominance

## Comparison Table (Fill During Re-Run)

| Metric | Before | After |
|---|---:|---:|
| System_Analyze null journey top-8 | 8 | TODO |
| System_Analyze null persona top-8 | 8 | TODO |
| Business_Analyze null journey top-8 | 8 | TODO |
| Business_Analyze null persona top-8 | 8 | TODO |
| UIUX_Design null journey top-8 | 8 | TODO |
| UIUX_Design null persona top-8 | 8 | TODO |
| LeadDev_Plan null journey top-8 | 8 | TODO |
| LeadDev_Plan null persona top-8 | 8 | TODO |
| Validate null journey top-8 | 8 | TODO |
| Validate null persona top-8 | 8 | TODO |

## Success Signals
- Most top hits now include non-null `journey` and `persona`.
- Fewer repeated IDs across node top-8 lists.
- Node evidence sets are more role/purpose-specific.

## Phase A Conclusion
- Core RAG path is preserving metadata.
- Null journey/persona issue is isolated to the MAF retrieval path that feeds checkpoint debug output.
