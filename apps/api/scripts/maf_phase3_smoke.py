# -*- coding: utf-8 -*-
"""Phase 6/7 integration smoke script.

What it does:
1) Creates a new run_id
2) Calls POST /maf/hello
3) Queries Postgres for checkpoints for that run
4) Validates Phase 6 checkpoint chain (with validate↔gap loop) and Phase 6 state fields
5) Phase 7: calls DB-truth audit endpoints for checkpoints + threads

Prereqs:
- API running locally (default: http://127.0.0.1:8000)
- API started with USE_MAF=1
- DATABASE_URL configured for apps/api so SessionLocal can connect
- Migrations applied (run_checkpoints table exists)

Run:
  cd apps/api
  .\.venv\Scripts\python.exe scripts\maf_phase3_smoke.py

Optional:
  .\.venv\Scripts\python.exe scripts\maf_phase3_smoke.py --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from sqlalchemy import text

# Ensure local imports (e.g., db.session) work when running from this subfolder.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from db.session import SessionLocal


def _post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=120) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw)


def _get_json(url: str) -> dict[str, Any]:
    req = Request(url, headers={"Accept": "application/json"}, method="GET")
    with urlopen(req, timeout=60) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw)


def _assert_monotonic_0_based(idxs: list[int]) -> tuple[bool, str]:
    if not idxs:
        return False, "no idxs"
    if idxs[0] != 0:
        return False, f"idx must start at 0, got {idxs[0]}"
    for a, b in zip(idxs, idxs[1:]):
        if b != a + 1:
            return False, f"idx not contiguous: {a} -> {b}"
    return True, "ok"


PHASE6_PREFIX_PHASE8 = [
    "NodeA",
    "NodeB",
    "DDA_Prepare",
    "System_Analyze",
    "Business_Analyze",
    "UIUX_Design",
    "LeadDev_Plan",
]

PHASE6_PREFIX_LEGACY = [
    "NodeA",
    "NodeB",
    "DDA_Prepare",
    "RAG_Search",
    "System_Analyze",
    "Business_Analyze",
    "UIUX_Design",
    "LeadDev_Plan",
]


def _validate_phase6_chain(node_ids: list[str]) -> tuple[bool, str]:
    if not node_ids:
        return False, "No checkpoints"

    if node_ids[-1] != "Compose":
        return False, f"Last checkpoint must be Compose, got {node_ids[-1]!r}"

    prefix = PHASE6_PREFIX_LEGACY if "RAG_Search" in node_ids else PHASE6_PREFIX_PHASE8

    if node_ids[: len(prefix)] != prefix:
        return False, (
            "Prefix mismatch. "
            f"Expected {prefix}, got {node_ids[:len(prefix)]}"
        )

    rest = node_ids[len(prefix) :]
    if not rest or rest[0] != "Validate":
        return False, f"Expected Validate after LeadDev_Plan, got {rest[0] if rest else None!r}"

    # Loop section: Validate -> (Compose) OR Validate -> Gap_Apply -> Validate -> ... -> Compose
    i = 0
    while i < len(rest):
        cur = rest[i]
        if cur == "Compose":
            if i != len(rest) - 1:
                return False, "Compose must be terminal"
            return True, "ok"

        if cur != "Validate":
            return False, f"Expected Validate at loop position {i}, got {cur!r}"

        if i + 1 >= len(rest):
            return False, "Validate cannot be terminal"

        nxt = rest[i + 1]
        if nxt == "Compose":
            i += 1
            continue

        if nxt != "Gap_Apply":
            return False, f"After Validate, expected Gap_Apply or Compose, got {nxt!r}"

        if i + 2 >= len(rest) or rest[i + 2] != "Validate":
            return False, "Gap_Apply must be followed by Validate"

        i += 2

    return False, "Unexpected end of chain"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()

    run_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())

    hello_url = f"{args.base_url.rstrip('/')}/maf/hello"

    print(f"POST {hello_url}")
    response = _post_json(
        hello_url,
        payload={
            "run_id": run_id,
            "session_id": session_id,
            "brief": {"title": "MAF Phase 6 smoke"},
        },
    )

    # OkEnvelope shape: {"ok": true, "data": {...}}
    data = response.get("data") if isinstance(response, dict) else None
    if not isinstance(data, dict):
        print("Unexpected response shape:")
        print(response)
        return 2

    print(f"run_id: {data.get('run_id')}")
    print(f"session_id: {data.get('session_id')}")
    print(f"latest_checkpoint_node_id: {data.get('latest_checkpoint_node_id')}")
    print(f"final_notes: {data.get('final_notes')}")

    if data.get("final_notes") != ["hello", "hello world"]:
        print("Unexpected notes; expected Phase 3 semantics to remain unchanged")
        return 4

    # Query DB for checkpoints.
    db = SessionLocal()
    try:
        rows = db.execute(
            text(
                """
                SELECT node_id, state_sha256, state_hash, idx, state_json
                FROM run_checkpoints
                WHERE run_id = :run_id
                ORDER BY idx ASC
                """
            ),
            {"run_id": run_id},
        ).fetchall()
    finally:
        db.close()

    if not rows:
        print("No checkpoints found in DB. Check:")
        print("- DATABASE_URL configured")
        print("- migrations applied (run_checkpoints exists)")
        print("- API is using the same database")
        return 3

    print("\nCheckpoints:")
    for node_id, state_sha256, state_hash, idx, _state_json in rows:
        h = state_sha256 or state_hash
        print(f"- {node_id} (idx={idx}): {h}")

    actual_nodes = [r[0] for r in rows]

    ok, reason = _validate_phase6_chain(actual_nodes)
    if not ok:
        print("\nUnexpected checkpoint chain")
        print("Reason:", reason)
        print("Actual:  ", actual_nodes)
        return 5

    final_state = rows[-1][4]
    if isinstance(final_state, str):
        final_state = json.loads(final_state)
    if not isinstance(final_state, dict):
        print("Final checkpoint state_json is not a dict")
        return 6

    pins = final_state.get("pins") or {}
    rag_manifest_hash = pins.get("rag_manifest_hash")

    print("\nFinal checkpoint checks:")
    print("- domain_pack present:", final_state.get("domain_pack") is not None)
    print("- agent_kit present:", final_state.get("agent_kit") is not None)
    print("- rag_hits present:  ", final_state.get("rag_hits") is not None)
    print("- context_pack present:", final_state.get("context_pack") is not None)
    print("- stories present:    ", isinstance(final_state.get("stories"), list))
    print("- uiux_pack present:   ", final_state.get("uiux_pack") is not None)
    print("- dev_plan present:    ", final_state.get("dev_plan") is not None)
    print("- quality_report present:", final_state.get("quality_report") is not None)
    print("- gap_report present:    ", final_state.get("gap_report") is not None)
    print("- quality_score present:", final_state.get("quality_score") is not None)
    print("- quality_score (0-1):   ", final_state.get("quality_score"))
    print("- iter_no:", final_state.get("iter_no"))
    print("- loop_history len:", len(final_state.get("loop_history") or []))
    print("- best_effort:", bool(final_state.get("best_effort") or False))
    print("- warnings len:", len(final_state.get("run_warnings") or []))
    print("- routing present:", final_state.get("routing") is not None)
    print("- artifacts count:", len(final_state.get("artifacts") or []))
    print("- pins.rag_manifest_hash:", rag_manifest_hash)

    if final_state.get("domain_pack") is None:
        print("Missing domain_pack in final state")
        return 7
    if final_state.get("agent_kit") is None:
        print("Missing agent_kit in final state")
        return 8
    if final_state.get("rag_hits") is None:
        print("Missing rag_hits in final state")
        return 9
    if not isinstance(rag_manifest_hash, str) or len(rag_manifest_hash) != 64:
        print("Missing/invalid pins.rag_manifest_hash in final state")
        return 10

    if final_state.get("context_pack") is None:
        print("Missing context_pack in final state")
        return 11
    if not isinstance(final_state.get("stories"), list) or not final_state.get("stories"):
        print("Missing/invalid stories in final state")
        return 12
    if final_state.get("quality_report") is None:
        print("Missing quality_report in final state")
        return 13
    if final_state.get("gap_report") is None:
        print("Missing gap_report in final state")
        return 14

    if final_state.get("uiux_pack") is None:
        print("Missing uiux_pack in final state")
        return 16
    if final_state.get("dev_plan") is None:
        print("Missing dev_plan in final state")
        return 17
    if final_state.get("quality_score") is None:
        print("Missing quality_score in final state")
        return 18

    try:
        qs = float(final_state.get("quality_score"))
    except Exception:
        print("Invalid quality_score type (expected number)")
        return 18

    if not (0.0 <= qs <= 1.0):
        print("quality_score is not normalized to 0-1")
        print("quality_score:", qs)
        return 18

    gap_apply_count = sum(1 for n in actual_nodes if n == "Gap_Apply")
    iter_no = int(final_state.get("iter_no") or 0)
    if iter_no != gap_apply_count:
        print("iter_no does not match number of Gap_Apply checkpoints")
        print("iter_no:", iter_no)
        print("Gap_Apply checkpoints:", gap_apply_count)
        return 19

    routing = final_state.get("routing") or {}
    if routing and routing.get("last_decision") != "compose":
        print("routing.last_decision is not 'compose' at final state")
        print("routing:", routing)
        return 20
    if not isinstance(final_state.get("artifacts"), list) or not final_state.get("artifacts"):
        print("Missing/invalid artifacts in final state")
        return 15

    # ------------------------------------------------------------------
    # Phase 7 smoke: DB-truth audit endpoints
    # ------------------------------------------------------------------

    # /maf/checkpoints/{run_id}
    checkpoints_url = f"{args.base_url.rstrip('/')}/maf/checkpoints/{run_id}"
    print(f"\nGET {checkpoints_url}")
    ck = _get_json(checkpoints_url)
    ck_data = ck.get("data") if isinstance(ck, dict) else None
    if not isinstance(ck_data, dict):
        print("Unexpected /maf/checkpoints response shape:")
        print(ck)
        return 21

    ck_list = ck_data.get("checkpoints")
    if not isinstance(ck_list, list) or not ck_list:
        print("/maf/checkpoints returned no checkpoints")
        return 22

    ck_nodes = [c.get("node_id") for c in ck_list if isinstance(c, dict)]
    if any(n is None for n in ck_nodes):
        print("/maf/checkpoints returned checkpoints missing node_id")
        return 23

    if list(ck_nodes) != list(actual_nodes):
        print("/maf/checkpoints nodes do not match DB query")
        print("endpoint:", ck_nodes)
        print("db:      ", actual_nodes)
        return 24

    ck_idxs = [c.get("idx") for c in ck_list if isinstance(c, dict)]
    if not all(isinstance(i, int) for i in ck_idxs):
        print("/maf/checkpoints returned non-integer idx")
        print("idxs:", ck_idxs)
        return 25

    ok_mono, reason = _assert_monotonic_0_based([int(i) for i in ck_idxs])
    if not ok_mono:
        print("/maf/checkpoints idx not monotonic:", reason)
        return 26

    last = ck_list[-1]
    if isinstance(last, dict) and last.get("node_id") != "Compose":
        print("/maf/checkpoints last node_id must be Compose")
        print("last:", last)
        return 27

    # /maf/threads/{run_id}
    threads_url = f"{args.base_url.rstrip('/')}/maf/threads/{run_id}"
    print(f"\nGET {threads_url}")
    th = _get_json(threads_url)
    th_data = th.get("data") if isinstance(th, dict) else None
    if not isinstance(th_data, dict):
        print("Unexpected /maf/threads response shape:")
        print(th)
        return 28

    agents = th_data.get("agents")
    if not isinstance(agents, list) or not agents:
        print("/maf/threads returned no agents")
        return 29

    if "runner" not in agents:
        print("/maf/threads missing expected 'runner' agent")
        print("agents:", agents)
        return 30

    # Validate every agent's thread payload and idx ordering.
    for agent in agents:
        agent_name = str(agent)
        thread_url = f"{args.base_url.rstrip('/')}/maf/threads/{run_id}/{agent_name}"
        print(f"\nGET {thread_url}")
        thread = _get_json(thread_url)
        thread_data = thread.get("data") if isinstance(thread, dict) else None
        if not isinstance(thread_data, dict):
            print("Unexpected /maf/threads/{agent} response shape:")
            print(thread)
            return 31

        messages = thread_data.get("messages")
        if not isinstance(messages, list) or not messages:
            print("/maf/threads/{agent} returned no messages")
            print("agent:", agent_name)
            return 32

        msg_idxs = [m.get("idx") for m in messages if isinstance(m, dict)]
        if not all(isinstance(i, int) for i in msg_idxs):
            print("/maf/threads/{agent} returned non-integer idx")
            print("agent:", agent_name)
            print("idxs:", msg_idxs)
            return 33

        ok_mono, reason = _assert_monotonic_0_based([int(i) for i in msg_idxs])
        if not ok_mono:
            print("/maf/threads/{agent} idx not monotonic:", reason)
            print("agent:", agent_name)
            return 34

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
