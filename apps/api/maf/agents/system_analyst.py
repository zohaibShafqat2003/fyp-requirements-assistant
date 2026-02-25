from __future__ import annotations

from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.agents._schema_guard import ContextPackMaf


def _safe_domain(domain_pack: dict[str, Any] | None) -> str:
    if not domain_pack:
        return "generic"
    dom = str(domain_pack.get("domain") or "").strip()
    return dom or "generic"


def _roles_from_agent_kit(agent_kit: dict[str, Any] | None) -> list[str]:
    roles: list[str] = []
    if not agent_kit:
        return roles

    agents = agent_kit.get("agents") or []
    for a in agents:
        r = (a.get("role") or "").strip()
        if r:
            roles.append(r)
    # stable unique order
    out: list[str] = []
    seen: set[str] = set()
    for r in roles:
        k = r.lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def build_context_pack(
    *,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]],
    rag_manifest_hash: str | None,
) -> dict[str, Any]:
    domain = _safe_domain(domain_pack)
    constraints = list((brief or {}).get("constraints") or [])
    scope = str((brief or {}).get("scope") or "").strip()

    roles = _roles_from_agent_kit(agent_kit)

    rag_ids = [str(h.get("id")) for h in rag_hits if h.get("id")]
    rag_titles = [str(h.get("title")) for h in rag_hits if h.get("title")]

    # Deterministic, slim sections.
    main_goals = []
    if scope:
        main_goals.append(scope[:220])
    main_goals.append(f"Deliver core requirements for {domain} in a deterministic pipeline.")

    assumptions = [
        "Requirements are captured as user stories with <= 6 acceptance criteria each.",
        "Artifacts are generated from canonical JSON for reproducibility.",
    ]
    if constraints:
        assumptions.append("Constraints: " + "; ".join([str(c).strip() for c in constraints if str(c).strip()]))
    if rag_manifest_hash:
        assumptions.append(f"RAG pinned manifest hash: {rag_manifest_hash}.")

    risks = [
        "Ambiguous requirements may reduce testability.",
        "Security/privacy requirements may be under-specified.",
        "Non-functional requirements may require explicit tagging.",
    ]

    core_journeys: list[str] = []
    j = (domain_pack or {}).get("journey")
    if j:
        core_journeys.append(str(j))

    # If we have no explicit journeys, provide a minimal deterministic seed.
    if not core_journeys:
        core_journeys = ["core"]

    pack = ContextPackMaf(
        domain=domain,
        main_goals=sorted(set([g for g in main_goals if g])),
        key_personas=sorted(set(roles))[:10],
        core_journeys=sorted(set(core_journeys)),
        risks=sorted(set([r for r in risks if r])),
        assumptions=[a for a in assumptions if a],
        rag_hit_ids=rag_ids[:20],
        rag_hit_titles=rag_titles[:20],
        rag_manifest_hash=rag_manifest_hash,
        version=1,
    )

    return pack.model_dump()


async def run_system_analyst_agent(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    brief: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]],
    rag_manifest_hash: str | None,
) -> dict[str, Any]:
    t0 = perf_counter()

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="system_analyst",
        type="agent_started",
        data={
            "node_id": node_id,
            "domain": _safe_domain(domain_pack),
            "hit_count": len(rag_hits),
        },
        node_id=node_id,
    )

    pack = build_context_pack(
        brief=brief,
        domain_pack=domain_pack,
        agent_kit=agent_kit,
        rag_hits=rag_hits,
        rag_manifest_hash=rag_manifest_hash,
    )

    latency_ms = int((perf_counter() - t0) * 1000)

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="system_analyst",
        type="agent_completed",
        data={
            "node_id": node_id,
            "domain": pack.get("domain"),
            "hit_count": len(rag_hits),
            "context_sections": [
                "main_goals",
                "key_personas",
                "core_journeys",
                "risks",
                "assumptions",
            ],
        },
        latency_ms=latency_ms,
        node_id=node_id,
    )

    return pack
