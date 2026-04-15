import asyncio
from unittest.mock import patch


class _Hit:
    def __init__(self):
        self.id = "US-C2-2535"
        self.score = 0.77
        self.domain = "hospital"
        self.journey = "opd_consultation"
        self.persona = "Nurse"
        self.tags = ["records", "care"]
        self.source = "C2_P1"
        self.title = "Record patient record for opd consultation"
        self.snippet = "As a nurse, I want to view medical records accurately so that clinical errors are reduced."
        self.normalized_terms_used = ["medical_record", "record", "nurse"]
        self.glossary_version = "1.1.0"
        self.embedding_model = "text-embedding-3-large"
        self.content_hash = "abc123hash"


class _Filters:
    def __init__(self, domain: str):
        self.domain = domain


def test_maf_tool_rag_search_preserves_metadata_fields():
    from maf.tools import rag as rag_tool

    def _fake_search_with_pinned_index(*, query, filters, k, pinned_manifest_hash=None):
        assert isinstance(filters, _Filters)
        assert filters.domain == "hospital"
        return ([_Hit()], {"domain": "hospital"}, "a" * 64)

    with patch("maf.tools.rag.RagSearchFilters", _Filters), patch(
        "rag.index.search_with_pinned_index", _fake_search_with_pinned_index
    ):
        out = asyncio.run(
            rag_tool._rag_search_impl(
                domain="hospital",
                query="opd consultation",
                k=5,
                pinned_manifest_hash=None,
            )
        )

    hits = out.get("hits") or []
    assert len(hits) == 1
    hit = hits[0]
    assert hit["id"] == "US-C2-2535"
    assert hit["journey"] == "opd_consultation"
    assert hit["persona"] == "Nurse"
    assert hit["tags"] == ["records", "care"]
    assert hit["source"] == "C2_P1"
    assert hit["snippet"].startswith("As a nurse")
    assert hit["normalized_terms_used"] == ["medical_record", "record", "nurse"]
    assert hit["glossary_version"] == "1.1.0"
    assert hit["embedding_model"] == "text-embedding-3-large"
    assert hit["content_hash"] == "abc123hash"
    assert (out.get("pins") or {}).get("rag_manifest_hash") == "a" * 64
