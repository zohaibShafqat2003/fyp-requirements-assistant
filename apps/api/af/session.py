# -*- coding: utf-8 -*-
"""AF session/thread adapter - Phase F.

Maps project session_id -> AF session metadata (af_session_id, af_thread_id).

Phase F: IDs are persisted to the DB sessions table so they survive process
restarts and are available for replay audit.  Falls back gracefully when the DB
is unavailable (in-process cache only, as in Phase E).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AfSession:
    session_id: str
    af_session_id: str
    af_thread_id: str
    # Kept for backward-compat
    thread_id: str | None = None


# In-process cache: session_id -> AfSession (fast path, avoids repeated DB hits)
_SESSION_CACHE: dict[str, AfSession] = {}


def _get_af_version() -> str | None:
    """Return the installed agent-framework version string, or None."""
    try:
        import importlib.metadata
        return importlib.metadata.version("agent-framework")
    except Exception:
        return None


async def get_or_create_af_session(
    session_id: str,
    *,
    db: Any = None,
) -> dict[str, Any]:
    """Return (or create) AF session metadata for the given session_id.

    Returns a dict with keys:
        af_session_id  - a stable AF-scoped session identifier
        af_thread_id   - a stable AF thread identifier

    Phase F: When *db* is provided the IDs are persisted on the sessions row
    so they survive process restarts and are available for replay/audit.

    IDs are deterministically derived from session_id:
      af_session_id = "af:<session_id>"
      af_thread_id  = "thread:<session_id>"
    """
    # 1. In-process cache hit.
    if session_id in _SESSION_CACHE:
        s = _SESSION_CACHE[session_id]
        return {"af_session_id": s.af_session_id, "af_thread_id": s.af_thread_id}

    af_version = _get_af_version()

    # 2. Try DB-backed lookup/persist (Phase F).
    if db is not None:
        try:
            from db.models import SessionDB

            existing = db.get(SessionDB, session_id)
            if existing is not None:
                if existing.af_session_id and existing.af_thread_id:
                    # Already persisted - just cache and return.
                    s = AfSession(
                        session_id=session_id,
                        af_session_id=existing.af_session_id,
                        af_thread_id=existing.af_thread_id,
                    )
                    _SESSION_CACHE[session_id] = s
                    return {"af_session_id": s.af_session_id, "af_thread_id": s.af_thread_id}

                # Not yet persisted - generate deterministic IDs and write back.
                af_session_id = f"af:{session_id}"
                af_thread_id = f"thread:{session_id}"
                existing.af_session_id = af_session_id
                existing.af_thread_id = af_thread_id
                if af_version is not None:
                    existing.af_version = af_version
                try:
                    db.add(existing)
                    db.commit()
                except Exception:
                    db.rollback()  # non-fatal - fall through to cache-only

                s = AfSession(
                    session_id=session_id,
                    af_session_id=af_session_id,
                    af_thread_id=af_thread_id,
                )
                _SESSION_CACHE[session_id] = s
                return {"af_session_id": s.af_session_id, "af_thread_id": s.af_thread_id}
        except Exception:
            pass  # DB unavailable - fall through to in-process only

    # 3. Fallback: in-process only (no DB - same deterministic IDs).
    af_session_id = f"af:{session_id}"
    af_thread_id = f"thread:{session_id}"
    s = AfSession(
        session_id=session_id,
        af_session_id=af_session_id,
        af_thread_id=af_thread_id,
    )
    _SESSION_CACHE[session_id] = s
    return {"af_session_id": s.af_session_id, "af_thread_id": s.af_thread_id}
