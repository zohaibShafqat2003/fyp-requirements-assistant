"""MAF Phase 7 - Thread persistence.

Stores per-agent message history in Postgres (`agent_messages`).

Goals:
- Auditability: exact inputs/outputs per agent/tool
- Resume/replay: deterministic ordering by (run_id, agent_name, idx)

This module uses parameterized SQL and does not require ORM models.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable
import json
import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session as DBSession


@dataclass(frozen=True)
class ThreadMessage:
    run_id: str
    agent_name: str
    role: str
    idx: int
    content: str | None
    content_json: dict[str, Any] | None
    tool_name: str | None
    tool_call_id: str | None
    created_at: datetime | None = None


def _is_postgres(db: DBSession) -> bool:
    try:
        bind = db.get_bind()
    except Exception:
        bind = None
    return bool(getattr(getattr(bind, "dialect", None), "name", None) == "postgresql")


def next_agent_idx(db: DBSession, *, run_id: str, agent_name: str) -> int:
    row = db.execute(
        text(
            """
            SELECT COALESCE(MAX(idx), -1) AS m
            FROM agent_messages
            WHERE run_id = :run_id AND agent_name = :agent
            """
        ),
        {"run_id": run_id, "agent": agent_name},
    ).mappings().first()
    m = int((row or {}).get("m", -1))
    return m + 1


def append_message(
    db: DBSession,
    *,
    run_id: str,
    agent_name: str,
    role: str,
    content: str | None = None,
    content_json: dict[str, Any] | None = None,
    tool_name: str | None = None,
    tool_call_id: str | None = None,
) -> ThreadMessage:
    idx = next_agent_idx(db, run_id=run_id, agent_name=agent_name)
    msg_id = str(uuid.uuid4())

    content_json_text = (
        json.dumps(content_json, ensure_ascii=False, separators=(",", ":"))
        if content_json is not None
        else None
    )

    if _is_postgres(db):
        sql = """
            INSERT INTO agent_messages (
                id, run_id, agent_name, role, content, content_json, tool_name, tool_call_id, idx
            )
            VALUES (
                :id, :run_id, :agent_name, :role, :content, CAST(:content_json AS JSONB), :tool_name, :tool_call_id, :idx
            )
            RETURNING run_id, agent_name, role, idx, content, content_json, tool_name, tool_call_id, created_at
        """
    else:
        # Non-Postgres test environments: store JSON as text.
        sql = """
            INSERT INTO agent_messages (
                id, run_id, agent_name, role, content, content_json, tool_name, tool_call_id, idx
            )
            VALUES (
                :id, :run_id, :agent_name, :role, :content, :content_json, :tool_name, :tool_call_id, :idx
            )
        """

    row = None
    params = {
        "id": msg_id,
        "run_id": run_id,
        "agent_name": agent_name,
        "role": role,
        "content": content,
        "content_json": content_json_text,
        "tool_name": tool_name,
        "tool_call_id": tool_call_id,
        "idx": idx,
    }

    if _is_postgres(db):
        row = db.execute(text(sql), params).mappings().first()
        db.commit()
    else:
        # INSERT returns no rows on SQLite and other non-Postgres engines.
        db.execute(text(sql), params)
        db.commit()

    if row is not None:
        cj = row.get("content_json")
        if isinstance(cj, str):
            try:
                cj = json.loads(cj)
            except Exception:
                cj = None
        return ThreadMessage(
            run_id=row["run_id"],
            agent_name=row["agent_name"],
            role=row["role"],
            idx=int(row["idx"]),
            content=row.get("content"),
            content_json=(cj if isinstance(cj, dict) else None),
            tool_name=row.get("tool_name"),
            tool_call_id=row.get("tool_call_id"),
            created_at=row.get("created_at"),
        )

    # Fallback when RETURNING not supported.
    return ThreadMessage(
        run_id=run_id,
        agent_name=agent_name,
        role=role,
        idx=idx,
        content=content,
        content_json=content_json,
        tool_name=tool_name,
        tool_call_id=tool_call_id,
        created_at=None,
    )


def load_thread(db: DBSession, *, run_id: str, agent_name: str) -> list[ThreadMessage]:
    rows: Iterable[dict[str, Any]] = db.execute(
        text(
            """
            SELECT role, content, content_json, tool_name, tool_call_id, idx, created_at
            FROM agent_messages
            WHERE run_id = :run_id AND agent_name = :agent
            ORDER BY idx ASC
            """
        ),
        {"run_id": run_id, "agent": agent_name},
    ).mappings().all()

    out: list[ThreadMessage] = []
    for r in rows:
        cj: Any = r.get("content_json")
        if isinstance(cj, str):
            try:
                cj = json.loads(cj)
            except Exception:
                cj = None
        out.append(
            ThreadMessage(
                run_id=run_id,
                agent_name=agent_name,
                role=str(r.get("role")),
                idx=int(r.get("idx")),
                content=(r.get("content") if r.get("content") is not None else None),
                content_json=(cj if isinstance(cj, dict) else None),
                tool_name=(r.get("tool_name") if r.get("tool_name") is not None else None),
                tool_call_id=(r.get("tool_call_id") if r.get("tool_call_id") is not None else None),
                created_at=r.get("created_at"),
            )
        )
    return out


def list_agents_for_run(db: DBSession, *, run_id: str) -> list[str]:
    """Return distinct agent_name values for a given run_id, ordered alphabetically."""
    rows = db.execute(
        text(
            """
            SELECT DISTINCT agent_name
            FROM agent_messages
            WHERE run_id = :run_id
            ORDER BY agent_name ASC
            """
        ),
        {"run_id": run_id},
    ).mappings().all()
    return [str(r["agent_name"]) for r in rows]


__all__ = [
    "ThreadMessage",
    "next_agent_idx",
    "append_message",
    "load_thread",
    "list_agents_for_run",
]
