import asyncio
from unittest.mock import patch


async def _noop_trace(*_a, **_k):
    return None


def _mk_state():
    from maf.state.contracts import RunState

    return RunState(
        run_id="run-s3b-2",
        session_id="sess-s3b-2",
        brief={"title": "T", "scope": "S"},
        domain_pack={"domain": "Hospital", "ontology_ref": "hospital-v1"},
    )


def test_rag_hit_maf_mapping_keeps_source_fields():
    from maf.providers.rag_provider import inject_rag

    async def fake_rag_search(**_kwargs):
        return {
            "hits": [
                {
                    "id": "h-2",
                    "score": 0.88,
                    "title": "RBAC for records",
                    "domain": "hospital",
                    "journey": "opd_consultation",
                    "persona": "Doctor",
                    "tags": ["security", "records"],
                    "source": "C2_P3",
                    "snippet": "As a doctor, I need role-based access to records",
                    "normalized_terms_used": ["rbac", "medical_record"],
                    "glossary_version": "1.1.0",
                    "embedding_model": "text-embedding-3-large",
                    "content_hash": "deadbeef",
                }
            ],
            "pins": {"rag_manifest_hash": "b" * 64},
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
                session_id="sess-s3b-2",
                run_id="run-s3b-2",
                state=_mk_state(),
                node_id="Business_Analyze",
                domain_id="hospital",
                settings=settings,
                rag_search_fn=fake_rag_search,
            )
        )

    assert out.rag_hits is not None
    hit = out.rag_hits.hits[0]
    assert hit.source == "C2_P3"
    assert hit.domain == "hospital"
    assert hit.tags == ["security", "records"]
    assert hit.snippet.startswith("As a doctor")
    assert hit.normalized_terms_used == ["rbac", "medical_record"]
    assert hit.glossary_version == "1.1.0"
    assert hit.embedding_model == "text-embedding-3-large"
    assert hit.content_hash == "deadbeef"
    assert hit.evidence_id == "h-2"
