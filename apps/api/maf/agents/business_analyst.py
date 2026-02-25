from __future__ import annotations

from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.agents._schema_guard import canonicalize_stories


def _roles_from_agent_kit(agent_kit: dict[str, Any] | None) -> list[str]:
    roles: list[str] = []
    if not agent_kit:
        return roles
    for a in (agent_kit.get("agents") or []):
        r = (a.get("role") or "").strip()
        if r:
            roles.append(r)

    out: list[str] = []
    seen: set[str] = set()
    for r in roles:
        k = r.lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def _modules_for_domain(domain: str) -> list[str]:
    d = (domain or "").lower()
    if "hospital" in d:
        return [
            "appointments",
            "patient_records",
            "billing",
            "labs",
            "pharmacy",
            "staff_admin",
        ]
    if "school" in d:
        return [
            "admissions",
            "attendance",
            "grades",
            "timetable",
            "fees",
            "parent_portal",
        ]
    if "ecommerce" in d or "shop" in d or "store" in d:
        return [
            "catalog",
            "search",
            "cart",
            "checkout",
            "orders",
            "returns",
        ]
    return ["core"]


def _journeys(context_pack: dict[str, Any] | None) -> list[str]:
    journeys = list((context_pack or {}).get("core_journeys") or [])
    journeys = [str(j).strip() for j in journeys if str(j).strip()]
    return journeys or ["core"]


def generate_stories(
    *,
    context_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hit_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    domain = str((context_pack or {}).get("domain") or "generic")
    roles = _roles_from_agent_kit(agent_kit) or ["User"]
    modules = _modules_for_domain(domain)
    journeys = _journeys(context_pack)

    rag_ids = list(rag_hit_ids or (context_pack or {}).get("rag_hit_ids") or [])

    stories: list[dict[str, Any]] = []
    for journey in journeys:
        for module in modules:
            for role in roles:
                title = f"{module.replace('_', ' ').title()}: {role} workflow"
                story_text = f"As a {role}, I want to use {module.replace('_', ' ')} so that I can complete my tasks efficiently."
                objective = f"Enable {role} to complete {module.replace('_', ' ')} tasks in the {domain} domain."

                flow = [
                    f"Open {module.replace('_', ' ')}",
                    "Review current information",
                    "Perform the required action",
                    "Confirm outcome",
                ]

                ac = [
                    "System displays required fields and validations.",
                    "User can complete the primary action without errors.",
                    "System logs the action for auditing.",
                    "Errors are shown with clear guidance.",
                    "Response time is acceptable under normal load.",
                    "Access is restricted to authorized roles.",
                ]

                stories.append(
                    {
                        "journey": str(journey),
                        "persona": str(role),
                        "title": title,
                        "story": story_text,
                        "objective": objective,
                        "flow": flow,
                        "ac": ac,
                        "tags": ["security", "usability"],
                        "links": {"rag_hit_ids": rag_ids[:8]},
                        "linked_nfr_ids": [],
                    }
                )

    # Enforce canonicalization + limits (max stories, max AC, stable ids).
    return canonicalize_stories(stories)


async def run_business_analyst_agent(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    context_pack: dict[str, Any] | None,
    agent_kit: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]] | None = None,
    rag_manifest_hash: str | None = None,
) -> list[dict[str, Any]]:
    t0 = perf_counter()

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="business_analyst",
        type="agent_started",
        data={
            "node_id": node_id,
            "domain": (context_pack or {}).get("domain"),
            "rag_hits_count": len(list(rag_hits or [])),
            "rag_manifest_hash": rag_manifest_hash,
        },
        node_id=node_id,
    )

    rag_hit_ids = [str(h.get("id")) for h in (rag_hits or []) if h.get("id")]
    stories = generate_stories(context_pack=context_pack, agent_kit=agent_kit, rag_hit_ids=rag_hit_ids)

    # Summaries
    roles_used = sorted({str(s.get("persona") or "") for s in stories if s.get("persona")})
    ac_counts = [len(s.get("ac") or []) for s in stories]
    avg_ac = (sum(ac_counts) / len(ac_counts)) if ac_counts else 0.0

    latency_ms = int((perf_counter() - t0) * 1000)

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="business_analyst",
        type="agent_completed",
        data={
            "node_id": node_id,
            "stories_count": len(stories),
            "avg_ac": round(avg_ac, 2),
            "roles_used": roles_used[:10],
        },
        latency_ms=latency_ms,
        node_id=node_id,
    )

    return stories
