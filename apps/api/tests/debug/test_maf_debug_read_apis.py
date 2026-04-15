from __future__ import annotations

import asyncio
from unittest.mock import patch

import routers.maf as maf_router


class _FakeResult:
    def __init__(self, row):
        self._row = row

    def mappings(self):
        return self

    def first(self):
        return self._row


class _FakeDB:
    def __init__(self, rows_by_key):
        self.rows_by_key = rows_by_key

    def execute(self, query, params):
        sql = str(query).lower()
        if "where run_id = :run_id and node_id = :node_id" in sql and "idx < :idx" not in sql:
            return _FakeResult(self.rows_by_key.get("current"))
        if "idx < :idx" in sql:
            return _FakeResult(self.rows_by_key.get("prev"))
        return _FakeResult(None)

    def close(self):
        return None


def test_debug_diff_endpoint_returns_changed_fields():
    current = {
        "node_id": "Business_Analyze",
        "idx": 5,
        "state_json": {
            "stories": [{"id": "story_1"}, {"id": "story_2"}],
            "iter_no": 1,
            "domain_pack": {"domain": "school"},
        },
        "created_at": None,
    }
    prev = {
        "node_id": "System_Analyze",
        "idx": 4,
        "state_json": {
            "stories": [{"id": "story_1"}],
            "iter_no": 0,
            "domain_pack": {"domain": "school"},
        },
        "created_at": None,
    }

    db = _FakeDB({"current": current, "prev": prev})
    with patch.object(maf_router, "_get_db", lambda: db), patch.object(
        maf_router.settings, "USE_MAF", True, create=True
    ), patch.object(maf_router.settings, "DEBUG", True, create=True):
        resp = asyncio.run(maf_router.debug_checkpoint_diff("run-1", "Business_Analyze"))

    assert resp.ok is True
    changed = set(resp.data["diff"]["changed_fields"])
    assert "stories" in changed
    assert "iter_no" in changed
    assert "domain_pack" not in changed


def test_debug_rag_endpoint_returns_query_and_hit_ids():
    current = {
        "node_id": "RAG_Search",
        "idx": 3,
        "state_json": {
            "rag_hits": {
                "query": "university admissions",
                "k": 8,
                "hits": [{"id": "h1"}, {"id": "h2"}],
            },
            "pins": {"rag_manifest_hash": "a" * 64},
        },
        "created_at": None,
    }

    db = _FakeDB({"current": current, "prev": None})
    with patch.object(maf_router, "_get_db", lambda: db), patch.object(
        maf_router.settings, "USE_MAF", True, create=True
    ), patch.object(maf_router.settings, "DEBUG", True, create=True):
        resp = asyncio.run(maf_router.debug_checkpoint_rag("run-1", "RAG_Search"))

    assert resp.ok is True
    rag = resp.data["rag"]
    assert rag["query"] == "university admissions"
    assert rag["k"] == 8
    assert rag["hits_count"] == 2
    assert rag["hit_ids"] == ["h1", "h2"]


def test_debug_rag_endpoint_returns_404_when_checkpoint_missing():
    db = _FakeDB({"current": None, "prev": None})
    with patch.object(maf_router, "_get_db", lambda: db), patch.object(
        maf_router.settings, "USE_MAF", True, create=True
    ), patch.object(maf_router.settings, "DEBUG", True, create=True):
        try:
            asyncio.run(maf_router.debug_checkpoint_rag("run-x", "RAG_Search"))
            assert False, "Expected HTTPException"
        except Exception as exc:
            from fastapi import HTTPException

            assert isinstance(exc, HTTPException)
            assert exc.status_code == 404
