# -*- coding: utf-8 -*-
"""
L5 – UIUX Specification Composer
Renders a UIUXPack (information architecture, screens, design tokens) to Markdown.
"""

from __future__ import annotations

from typing import Any, Dict, List


def _pack_to_dict(pack: Any) -> dict:
    """Safely convert a UIUXPack (Pydantic or plain dict) to a dict."""
    if hasattr(pack, "model_dump"):
        return pack.model_dump()
    if hasattr(pack, "dict"):
        return pack.dict()
    if isinstance(pack, dict):
        return pack
    return getattr(pack, "__dict__", {})


def compose_uiux_spec(uiux_pack: Any) -> bytes:
    """
    Render a UIUX design pack to a human-readable Markdown document.

    Sections:
    1. Information Architecture (IA sections + navigation)
    2. Screens (per-screen: purpose, journey, components, UI ACs, states, permissions)
    3. Design Tokens (colours, typography, spacing)
    4. Global UI Acceptance Criteria
    5. UIUX Risks

    Returns UTF-8 encoded Markdown bytes (empty doc if pack is None / empty).
    """
    if not uiux_pack:
        return b"# UI/UX Specification (Draft)\n\n> No UIUX pack was generated.\n"

    p = _pack_to_dict(uiux_pack)

    lines: List[str] = []
    lines.append("# UI/UX Specification (Draft)")
    lines.append("")
    lines.append("> Auto-generated from the UIUX Design agent output.")
    lines.append("> Intended as a starting point for the frontend/design team.")
    lines.append("")

    # ── 1. Information Architecture ──────────────────────────────────────────
    ia = p.get("information_architecture") or {}
    sections = ia.get("sections") or []
    navigation = ia.get("navigation") or []

    lines.append("## 1. Information Architecture")
    lines.append("")

    if sections:
        lines.append("### Sections")
        lines.append("")
        for sec in sections:
            name = sec.get("name") or "(unnamed)"
            purpose = sec.get("purpose") or ""
            if purpose:
                lines.append(f"- **{name}** — {purpose}")
            else:
                lines.append(f"- **{name}**")
        lines.append("")

    if navigation:
        lines.append("### Navigation")
        lines.append("")
        for nav in navigation:
            lines.append(f"- {nav}")
        lines.append("")

    if not sections and not navigation:
        lines.append("_No information architecture defined._")
        lines.append("")

    # ── 2. Screens ───────────────────────────────────────────────────────────
    screens = p.get("screens") or []
    lines.append("## 2. Screens")
    lines.append("")

    if not screens:
        lines.append("_No screens defined._")
        lines.append("")
    else:
        lines.append(f"> {len(screens)} screen(s) defined.")
        lines.append("")

        # Group by journey for readability
        by_journey: Dict[str, List[dict]] = {}
        for scr in screens:
            j = scr.get("journey") or "General"
            by_journey.setdefault(j, []).append(scr)

        for journey in sorted(by_journey.keys()):
            j_label = journey.replace("_", " ").title()
            lines.append(f"### Journey: {j_label}")
            lines.append("")

            for scr in by_journey[journey]:
                name = scr.get("name") or "(unnamed)"
                purpose = scr.get("purpose") or ""
                components = scr.get("components") or []
                ui_acs = scr.get("ui_acceptance_criteria") or []
                states = scr.get("states") or {}
                perms = scr.get("permissions_required") or []
                story_ids = scr.get("derived_from_story_ids") or []

                lines.append(f"#### {name}")
                lines.append("")
                if purpose:
                    lines.append(f"**Purpose:** {purpose}")
                    lines.append("")
                if story_ids:
                    lines.append(f"**Derived from:** {', '.join(story_ids)}")
                    lines.append("")
                if components:
                    lines.append("**Components:**")
                    for c in components:
                        lines.append(f"- {c}")
                    lines.append("")
                if perms:
                    lines.append(f"**Permissions:** {', '.join(perms)}")
                    lines.append("")
                if ui_acs:
                    lines.append("**UI Acceptance Criteria:**")
                    for ac in ui_acs:
                        lines.append(f"- {ac}")
                    lines.append("")
                if states:
                    lines.append("**States:**")
                    for state_name, desc in sorted(states.items()):
                        lines.append(f"- **{state_name}:** {desc}")
                    lines.append("")

    # ── 3. Design Tokens ─────────────────────────────────────────────────────
    tokens = p.get("design_tokens") or {}
    colors = tokens.get("colors") or []
    typography = tokens.get("typography") or []
    spacing = tokens.get("spacing") or []

    lines.append("## 3. Design Tokens")
    lines.append("")

    if colors:
        lines.append("### Colors")
        for c in colors:
            lines.append(f"- {c}")
        lines.append("")

    if typography:
        lines.append("### Typography")
        for t in typography:
            lines.append(f"- {t}")
        lines.append("")

    if spacing:
        lines.append("### Spacing")
        for s in spacing:
            lines.append(f"- {s}")
        lines.append("")

    if not colors and not typography and not spacing:
        lines.append("_No design tokens defined._")
        lines.append("")

    # ── 4. Global UI Acceptance Criteria ─────────────────────────────────────
    global_acs: Dict[str, list] = p.get("ui_acceptance_criteria") or {}
    if global_acs:
        lines.append("## 4. Global UI Acceptance Criteria")
        lines.append("")
        for category in sorted(global_acs.keys()):
            cat_label = category.replace("_", " ").title()
            lines.append(f"### {cat_label}")
            for ac in global_acs[category]:
                lines.append(f"- {ac}")
            lines.append("")

    # ── 5. Risks ─────────────────────────────────────────────────────────────
    risks = p.get("risks") or []
    if risks:
        lines.append("## 5. UIUX Risks")
        lines.append("")
        for r in risks:
            lines.append(f"- {r}")
        lines.append("")

    markdown = "\n".join(lines).strip() + "\n"
    return markdown.encode("utf-8")
