# -*- coding: utf-8 -*-
"""MAF Phase 3 - Checkpoint persistence.

Implements persisted checkpoints in Postgres using the existing `run_checkpoints` table
(created via Alembic migration 494c9713a428...).

We intentionally keep this module lightweight (no ORM model required) and use
parameterized SQL.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping
import uuid
import json

from sqlalchemy import text
from sqlalchemy.orm import Session as DBSession

from maf.state.canonical import canonical_json_bytes
from maf.state.hashing import sha256_hex


@dataclass(frozen=True)
class CheckpointRecord:
    run_id: str
    session_id: str
    node_id: str
    state_hash: str
    state_json: dict[str, Any]
    state_sha256: str | None = None
    idx: int | None = None
    created_at: datetime | None = None
    # Phase F — AF checkpoint traceability
    af_checkpoint_id: str | None = None
    af_state_sha256: str | None = None


def _is_postgres(db: DBSession) -> bool:
    try:
        bind = db.get_bind()
    except Exception:
        bind = None
    return bool(getattr(getattr(bind, "dialect", None), "name", None) == "postgresql")


def _parse_state_json(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, dict):
                return dict(parsed)
        except Exception:
            pass
    return {}


def compute_state_sha256(state: Mapping[str, Any]) -> str:
    """Compute deterministic state hash (SHA-256 over canonical JSON)."""
    return sha256_hex(canonical_json_bytes(state))


def _next_checkpoint_idx(db: DBSession, *, run_id: str) -> int:
    row = db.execute(
        text(
            """
            SELECT COALESCE(MAX(idx), -1) AS m
            FROM run_checkpoints
            WHERE run_id = :run_id
            """
        ),
        {"run_id": run_id},
    ).mappings().first()
    m = int((row or {}).get("m", -1))
    return m + 1


def save_checkpoint(
    db: DBSession,
    *,
    run_id: str,
    session_id: str,
    node_id: str,
    state: Mapping[str, Any],
    idx: int | None = None,
) -> CheckpointRecord:
    """Persist a checkpoint row and return the stored record."""
    state_json = dict(state)
    state_hash = compute_state_sha256(state_json)
    state_sha256 = state_hash

    # Idempotency: if this exact checkpoint already exists, return it.
    existing = db.execute(
        text(
            """
            SELECT run_id, session_id, node_id, state_hash, state_sha256, idx, state_json, created_at
            FROM run_checkpoints
            WHERE run_id = :run_id AND node_id = :node_id AND state_hash = :state_hash
            ORDER BY idx DESC, created_at DESC, id DESC
            LIMIT 1
            """
        ),
        {"run_id": run_id, "node_id": node_id, "state_hash": state_hash},
    ).mappings().first()

    if existing:
        sj = _parse_state_json(existing.get("state_json"))
        return CheckpointRecord(
            run_id=existing["run_id"],
            session_id=existing["session_id"],
            node_id=existing["node_id"],
            state_hash=existing["state_hash"],
            state_sha256=existing.get("state_sha256"),
            idx=existing.get("idx"),
            state_json=sj,
            created_at=existing.get("created_at"),
        )

    checkpoint_id = str(uuid.uuid4())

    # psycopg2 can't adapt a raw dict for a parameter in a plain text() query.
    # Send JSON text and cast to jsonb in SQL.
    state_json_text = json.dumps(state_json, ensure_ascii=False, separators=(",", ":"))

    if idx is None:
        idx = _next_checkpoint_idx(db, run_id=run_id)

    if _is_postgres(db):
        sql = """
            INSERT INTO run_checkpoints (
                id, run_id, session_id, node_id, state_hash, state_sha256, idx, state_json
            )
            VALUES (
                :id, :run_id, :session_id, :node_id, :state_hash, :state_sha256, :idx, CAST(:state_json AS JSONB)
            )
            RETURNING run_id, session_id, node_id, state_hash, state_sha256, idx, state_json, created_at
        """
    else:
        # Non-Postgres test environments: store JSON as text.
        sql = """
            INSERT INTO run_checkpoints (
                id, run_id, session_id, node_id, state_hash, state_sha256, idx, state_json
            )
            VALUES (
                :id, :run_id, :session_id, :node_id, :state_hash, :state_sha256, :idx, :state_json
            )
        """

    params = {
        "id": checkpoint_id,
        "run_id": run_id,
        "session_id": session_id,
        "node_id": node_id,
        "state_hash": state_hash,
        "state_sha256": state_sha256,
        "idx": idx,
        "state_json": state_json_text,
    }

    row = None
    if _is_postgres(db):
        row = db.execute(text(sql), params).mappings().first()
        db.commit()

    else:
        # Non-Postgres path: INSERT returns no rows.
        db.execute(text(sql), params)
        db.commit()

    # Postgres path: RETURNING provides the inserted row.
    if row is not None:
        return CheckpointRecord(
            run_id=row["run_id"],
            session_id=row["session_id"],
            node_id=row["node_id"],
            state_hash=row["state_hash"],
            state_sha256=row.get("state_sha256"),
            idx=row.get("idx"),
            state_json=_parse_state_json(row.get("state_json")),
            created_at=row.get("created_at"),
        )

    # Non-Postgres path: no RETURNING support; fetch it back deterministically.
    fetched = db.execute(
        text(
            """
            SELECT run_id, session_id, node_id, state_hash, state_sha256, idx, state_json, created_at
            FROM run_checkpoints
            WHERE run_id = :run_id AND node_id = :node_id AND state_hash = :state_hash
            ORDER BY idx DESC, created_at DESC, id DESC
            LIMIT 1
            """
        ),
        {"run_id": run_id, "node_id": node_id, "state_hash": state_hash},
    ).mappings().first()

    if not fetched:
        raise RuntimeError("Failed to persist checkpoint (inserted row not found)")

    return CheckpointRecord(
        run_id=fetched["run_id"],
        session_id=fetched["session_id"],
        node_id=fetched["node_id"],
        state_hash=fetched["state_hash"],
        state_sha256=fetched.get("state_sha256"),
        idx=fetched.get("idx"),
        state_json=_parse_state_json(fetched.get("state_json")),
        created_at=fetched.get("created_at"),
    )


def set_af_ref(
    db: DBSession,
    *,
    run_id: str,
    node_id: str,
    state_hash: str,
    af_checkpoint_id: str,
    af_state_sha256: str | None = None,
) -> None:
    """Persist AF checkpoint reference onto an existing checkpoint row (Phase F).

    Uses run_id + node_id + state_hash to identify the row so this is safe
    to call even when the checkpoint id is not known.
    For Postgres the UPDATE is a no-op when columns are already set.
    """
    sql = """
        UPDATE run_checkpoints
        SET af_checkpoint_id = :af_cp,
            af_state_sha256  = COALESCE(af_state_sha256, :af_sha)
        WHERE run_id    = :run_id
          AND node_id   = :node_id
          AND state_hash = :state_hash
    """
    try:
        db.execute(
            text(sql),
            {
                "af_cp":      af_checkpoint_id,
                "af_sha":     af_state_sha256 or state_hash,
                "run_id":     run_id,
                "node_id":    node_id,
                "state_hash": state_hash,
            },
        )
        db.commit()
    except Exception:
        db.rollback()
        # Non-fatal — AF ref is supplementary metadata.


def get_latest_checkpoint(db: DBSession, *, run_id: str) -> CheckpointRecord | None:
    """Fetch the latest checkpoint for a run_id, or None."""
    row = db.execute(
        text(
            """
            SELECT run_id, session_id, node_id, state_hash, state_sha256, idx, state_json, created_at
            FROM run_checkpoints
            WHERE run_id = :run_id
            ORDER BY idx DESC, created_at DESC, id DESC
            LIMIT 1
            """
        ),
        {"run_id": run_id},
    ).mappings().first()

    if not row:
        return None

    return CheckpointRecord(
        run_id=row["run_id"],
        session_id=row["session_id"],
        node_id=row["node_id"],
        state_hash=row["state_hash"],
        state_sha256=row.get("state_sha256"),
        idx=row.get("idx"),
        state_json=_parse_state_json(row.get("state_json")),
        created_at=row.get("created_at"),
        af_checkpoint_id=row.get("af_checkpoint_id"),
        af_state_sha256=row.get("af_state_sha256"),
    )


def load_state_from_checkpoint(record: CheckpointRecord) -> dict[str, Any]:
    """Extract state JSON from a checkpoint record."""
    return dict(record.state_json)


__all__ = [
    "CheckpointRecord",
    "compute_state_sha256",
    "save_checkpoint",
    "set_af_ref",
    "get_latest_checkpoint",
    "load_state_from_checkpoint",
]
