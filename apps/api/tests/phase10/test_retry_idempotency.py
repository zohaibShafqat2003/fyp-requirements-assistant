# -*- coding: utf-8 -*-
from __future__ import annotations

from unittest.mock import MagicMock


def test_phase10_retry_idempotency_repo_insert_artifact_upserts_by_kind():
    """DB-layer idempotency proof: insert_artifact should not duplicate (run_id, kind)."""
    from db import repo

    db = MagicMock()

    # Run exists so session_id can be derived.
    run = MagicMock()
    run.session_id = "sess-1"
    db.get.return_value = run

    # First call: no existing artifact.
    q = MagicMock()
    q.filter.return_value = q
    q.first.return_value = None
    db.query.return_value = q

    a1 = repo.insert_artifact(
        db,
        run_id="run-1",
        kind="stories_json",
        storage_key="run-1/stories.json",
        content_type="application/json",
        bytes_=10,
        sha256="a" * 64,
    )
    assert a1 is not None

    # Second call: existing artifact present (same kind) → should update/return without adding a new row.
    existing = MagicMock()
    existing.kind = "stories_json"
    existing.run_id = "run-1"
    existing.sha256 = "a" * 64
    q.first.return_value = existing

    a2 = repo.insert_artifact(
        db,
        run_id="run-1",
        kind="stories_json",
        storage_key="run-1/stories.json",
        content_type="application/json",
        bytes_=10,
        sha256="a" * 64,
    )
    assert a2 is existing
