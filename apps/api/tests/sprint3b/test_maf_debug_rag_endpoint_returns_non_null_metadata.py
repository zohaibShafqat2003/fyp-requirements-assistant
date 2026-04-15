import asyncio
from unittest.mock import patch


def test_maf_debug_rag_endpoint_returns_non_null_metadata():
    from routers import maf as maf_router

    class _FakeMappings:
        def __init__(self, row):
            self._row = row

        def first(self):
            return self._row

    class _FakeResult:
        def __init__(self, row):
            self._row = row

        def mappings(self):
            return _FakeMappings(self._row)

    class _FakeDB:
        def __init__(self, row):
            self._row = row

        def execute(self, *_args, **_kwargs):
            return _FakeResult(self._row)

        def close(self):
            return None

    row = {
        "idx": 10,
        "created_at": None,
        "state_json": {
            "rag_hits": {
                "query": "opd consultation",
                "k": 8,
                "hits": [
                    {
                        "id": "US-C2-2535",
                        "title": "Record patient record for opd consultation",
                        "journey": "opd_consultation",
                        "persona": "Nurse",
                        "tags": ["records"],
                        "source": "C2_P1",
                    }
                ],
            },
            "pins": {"rag_manifest_hash": "hash"},
        },
    }

    fake_db = _FakeDB(row)

    with patch.object(maf_router.settings, "USE_MAF", True), patch.object(maf_router.settings, "DEBUG", True, create=True), patch(
        "routers.maf._get_db", lambda: fake_db
    ):
        resp = asyncio.run(maf_router.debug_checkpoint_rag("run-1", "System_Analyze"))

    hits = resp.data["rag"]["hits"]
    assert len(hits) == 1
    assert hits[0]["journey"] == "opd_consultation"
    assert hits[0]["persona"] == "Nurse"
