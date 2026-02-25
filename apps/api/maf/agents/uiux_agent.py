from __future__ import annotations

from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.state.contracts import UIUXPack, InformationArchitecture, IASection, ScreenSpec, DesignTokens


def _stable_unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for s in items:
        k = s.strip()
        if not k:
            continue
        kk = k.lower()
        if kk in seen:
            continue
        seen.add(kk)
        out.append(k)
    return out


def _infer_screens_from_stories(stories: list[dict[str, Any]]) -> list[str]:
    # Deterministic mapping from story titles/tags to a minimal screen set.
    keywords = []
    for s in stories:
        title = str(s.get("title") or "").lower()
        tags = [str(t).lower() for t in (s.get("tags") or [])]
        keywords.extend([title, *tags])

    def has_any(*subs: str) -> bool:
        return any(sub in k for k in keywords for sub in subs)

    screens: list[str] = ["Home"]
    if has_any("login", "auth", "sign in"):
        screens.append("Sign In")
    if has_any("profile", "account", "settings"):
        screens.append("Profile")
    if has_any("search", "browse", "catalog"):
        screens.append("Search")
    if has_any("create", "add", "new"):
        screens.append("Create")
    if has_any("review", "approve", "verify"):
        screens.append("Review")
    if has_any("report", "analytics", "dashboard"):
        screens.append("Dashboard")

    return _stable_unique(screens)


def build_uiux_pack(
    *,
    stories: list[dict[str, Any]] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
) -> dict[str, Any]:
    stories = list(stories or [])

    journeys = []
    for s in stories:
        j = str(s.get("journey") or "").strip()
        if j:
            journeys.append(j)
    journeys = sorted({j.lower(): j for j in journeys}.values(), key=lambda x: x.lower())

    sections = [IASection(name="Home", purpose="Entry point for the product")]
    for j in journeys[:10]:
        sections.append(IASection(name=j.title(), purpose=f"Journey: {j}"))

    nav = ["Home", *[s.name for s in sections[1:]]]

    screen_names = _infer_screens_from_stories(stories)
    screens = [
        ScreenSpec(
            name=n,
            purpose=f"Primary screen: {n}",
            components=["Header", "Content", "Primary Action"],
        )
        for n in screen_names
    ]

    # Simple deterministic tokens; do not invent branding.
    tokens = DesignTokens(
        colors=["neutral", "primary", "danger"],
        typography=["base", "heading"],
        spacing=["xs", "sm", "md", "lg"],
    )

    # UI acceptance criteria keyed by story id (stable ordering).
    ui_ac: dict[str, list[str]] = {}
    for s in stories:
        sid = str(s.get("id") or "")
        if not sid:
            continue
        ui_ac[sid] = [
            "UI matches the described flow steps.",
            "All required inputs have validation and helpful error messages.",
        ]

    risks = [
        "Navigation may not cover all journeys; ensure IA includes missing flows.",
        "Accessibility requirements may be under-specified; add measurable ACs.",
    ]

    pack = UIUXPack(
        information_architecture=InformationArchitecture(sections=sections, navigation=nav),
        screens=screens,
        design_tokens=tokens,
        ui_acceptance_criteria={k: ui_ac[k] for k in sorted(ui_ac.keys())},
        risks=sorted(_stable_unique(risks), key=lambda x: x.lower()),
    )

    return pack.model_dump()


async def run_uiux_agent(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    stories: list[dict[str, Any]] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]] | None = None,
    rag_manifest_hash: str | None = None,
) -> dict[str, Any]:
    t0 = perf_counter()

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="uiux_agent",
        type="agent_started",
        data={
            "node_id": node_id,
            "story_count": len(list(stories or [])),
            "rag_hits_count": len(list(rag_hits or [])),
            "rag_manifest_hash": rag_manifest_hash,
        },
        node_id=node_id,
    )

    pack = build_uiux_pack(stories=stories, context_pack=context_pack, domain_pack=domain_pack)

    latency_ms = int((perf_counter() - t0) * 1000)

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="uiux_agent",
        type="agent_completed",
        data={
            "node_id": node_id,
            "screen_count": len((pack.get("screens") or [])),
        },
        latency_ms=latency_ms,
        node_id=node_id,
    )

    return pack
