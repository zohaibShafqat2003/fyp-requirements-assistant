import asyncio
from unittest.mock import patch


def _mk_state():
    from maf.state.contracts import RunState

    return RunState(
        run_id="run-s3b-1",
        session_id="sess-s3b-1",
        brief={"title": "T", "scope": "S"},
        domain_pack={"domain": "Hospital", "ontology_ref": "hospital-v1"},
    )


async def _noop_trace(*_a, **_k):
    return None


def test_maf_rag_provider_preserves_journey_and_persona():
    from maf.providers.rag_provider import inject_rag

    async def fake_rag_search(**_kwargs):
        return {
            "hits": [
                {
                    "id": "h-1",
                    "score": 0.91,
                    "title": "Schedule outpatient consultation",
                    "journey": "opd_consultation",
                    "persona": "Nurse",
                    "source": "C2_P1",
                }
            ],
            "pins": {"rag_manifest_hash": "a" * 64},
        }

    settings = type(
        "S",
        (),
        {"MAF_RAG_MODE": "per_step", "MAF_RAG_K": 8, "MAF_RAG_MIN_SCORE": 0.0, "MAF_RAG_QUERY_CAP": 800},
    )()

    with patch("maf.providers.rag_provider.emit_trace", _noop_trace):
        out = asyncio.run(
            inject_rag(
                db=None,
                session_id="sess-s3b-1",
                run_id="run-s3b-1",
                state=_mk_state(),
                node_id="System_Analyze",
                domain_id="hospital",
                settings=settings,
                rag_search_fn=fake_rag_search,
            )
        )

    assert out.rag_hits is not None
    assert len(out.rag_hits.hits) == 1
    hit = out.rag_hits.hits[0]
    assert hit.id == "h-1"
    assert hit.journey == "opd_consultation"
    assert hit.persona == "Nurse"
