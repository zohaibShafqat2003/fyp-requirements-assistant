# -*- coding: utf-8 -*-
"""L5 - UIUX Specification Composer."""

from __future__ import annotations

from typing import Any


def _pack_to_dict(pack: Any) -> dict[str, Any]:
    if hasattr(pack, "model_dump"):
        return pack.model_dump()
    if hasattr(pack, "dict"):
        return pack.dict()
    if isinstance(pack, dict):
        return dict(pack)
    return getattr(pack, "__dict__", {}) or {}


def _safe_text(value: Any, default: str = "n/a") -> str:
    text = str(value or "").strip()
    return text if text else default


def compose_uiux_spec(uiux_pack: Any) -> bytes:
    if not uiux_pack:
        return b"# UI/UX Specification (Draft)\n\n> No UIUX pack was generated.\n"

    p = _pack_to_dict(uiux_pack)
    generation = dict(p.get("generation") or {})
    screens = list(p.get("screens") or [])
    contracts = list(p.get("ui_contracts") or [])

    story_ids = sorted({
        str(story_id).strip()
        for screen in screens
        for story_id in list((screen or {}).get("derived_from_story_ids") or [])
        if str(story_id).strip()
    })
    mapped_story_count = int(generation.get("mapped_story_count") or len(story_ids))
    selected_stories = int(generation.get("selected_stories") or p.get("selected_story_count") or mapped_story_count or 0)
    total_stories = int(generation.get("total_stories") or p.get("total_story_count") or selected_stories or mapped_story_count or 0)
    if selected_stories <= 0:
        selected_stories = mapped_story_count
    if total_stories <= 0:
        total_stories = selected_stories
    story_mapping_coverage = float(generation.get("story_mapping_coverage") or round(mapped_story_count / max(1, selected_stories), 4))
    unmapped_story_count = int(generation.get("unmapped_story_count") or max(selected_stories - mapped_story_count, 0))
    validation_ok = bool(generation.get("validation_ok")) if "validation_ok" in generation else (unmapped_story_count == 0 and len(screens) > 0 and len(contracts) > 0)

    lines: list[str] = []
    lines.append("# UI/UX Specification (Draft)")
    lines.append("")
    lines.append("> Auto-generated from the UIUX Design agent output.")
    lines.append("")

    lines.append("## 0. UIUX Generation Summary")
    lines.append("")
    lines.append("| Field | Value |")
    lines.append("|---|---|")
    lines.append(f"| Selected Source | {_safe_text(generation.get('selected_source'), _safe_text(p.get('selected_source'), 'unknown'))} |")
    lines.append(f"| Fallback Reason | {_safe_text(generation.get('fallback_reason'), _safe_text(p.get('fallback_reason'), 'none'))} |")
    lines.append(f"| Continued Best Effort | {str(bool(generation.get('continued_best_effort'))).lower()} |")
    lines.append(f"| Coverage Scope | {_safe_text(generation.get('coverage_scope'), _safe_text(p.get('coverage_scope'), 'unknown'))} |")
    lines.append(f"| Total Stories | {total_stories} |")
    lines.append(f"| Selected Stories | {selected_stories} |")
    lines.append(f"| Mapped Stories | {mapped_story_count} |")
    lines.append(f"| Story Mapping Coverage | {story_mapping_coverage} |")
    lines.append(f"| Unmapped Stories | {unmapped_story_count} |")
    lines.append(f"| Screens | {len(screens)} |")
    lines.append(f"| UI Contracts | {len(contracts)} |")
    lines.append(f"| Validation OK | {str(validation_ok).lower()} |")
    lines.append("")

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
            lines.append(f"- **{name}** - {purpose}" if purpose else f"- **{name}**")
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

    lines.append("## 2. Screens")
    lines.append("")
    if not screens:
        lines.append("_No screens defined._")
        lines.append("")
    else:
        lines.append(f"> {len(screens)} screen(s) defined.")
        lines.append("")
        by_journey: dict[str, list[dict[str, Any]]] = {}
        for screen in screens:
            journey = str((screen or {}).get("journey") or "General")
            by_journey.setdefault(journey, []).append(screen or {})

        for journey in sorted(by_journey.keys()):
            lines.append(f"### Journey: {journey.replace('_', ' ').title()}")
            lines.append("")
            for screen in by_journey[journey]:
                name = str(screen.get("name") or "(unnamed)")
                lines.append(f"#### {name}")
                lines.append("")
                lines.append(f"**Screen ID:** {_safe_text(screen.get('screen_id'))}")
                lines.append("")
                lines.append(f"**Grounding:** {_safe_text(screen.get('grounding_status'), 'unverified')}")
                lines.append("")
                evidence = list(screen.get("evidence_ids") or [])
                lines.append(f"**Evidence:** {', '.join(evidence) if evidence else 'none'}")
                lines.append("")
                story_refs = list(screen.get("derived_from_story_ids") or [])
                lines.append(f"**Derived from:** {', '.join(story_refs) if story_refs else 'none'}")
                lines.append("")

                purpose = str(screen.get("purpose") or "").strip()
                if purpose:
                    lines.append(f"**Purpose:** {purpose}")
                    lines.append("")

                components = list(screen.get("components") or [])
                if components:
                    lines.append("**Components:**")
                    for component in components:
                        lines.append(f"- {component}")
                    lines.append("")

                perms = list(screen.get("permissions_required") or [])
                if perms:
                    lines.append(f"**Permissions:** {', '.join(perms)}")
                    lines.append("")

                ui_acs = list(screen.get("ui_acceptance_criteria") or [])
                if ui_acs:
                    lines.append("**UI Acceptance Criteria:**")
                    for ac in ui_acs:
                        lines.append(f"- {ac}")
                    lines.append("")

                states = dict(screen.get("states") or {})
                if states:
                    lines.append("**States:**")
                    for state_name in sorted(states.keys()):
                        lines.append(f"- **{state_name}:** {states[state_name]}")
                    lines.append("")

    tokens = p.get("design_tokens") or {}
    colors = list(tokens.get("colors") or [])
    typography = list(tokens.get("typography") or [])
    spacing = list(tokens.get("spacing") or [])
    lines.append("## 3. Design Tokens")
    lines.append("")
    if colors:
        lines.append("### Colors")
        for color in colors:
            lines.append(f"- {color}")
        lines.append("")
    if typography:
        lines.append("### Typography")
        for item in typography:
            lines.append(f"- {item}")
        lines.append("")
    if spacing:
        lines.append("### Spacing")
        for item in spacing:
            lines.append(f"- {item}")
        lines.append("")
    if not colors and not typography and not spacing:
        lines.append("_No design tokens defined._")
        lines.append("")

    global_acs = dict(p.get("ui_acceptance_criteria") or {})
    if global_acs:
        lines.append("## 4. Global UI Acceptance Criteria")
        lines.append("")
        for category in sorted(global_acs.keys()):
            lines.append(f"### {category.replace('_', ' ').title()}")
            for ac in list(global_acs.get(category) or []):
                lines.append(f"- {ac}")
            lines.append("")

    risks = list(p.get("risks") or [])
    if risks:
        lines.append("## 5. UIUX Risks")
        lines.append("")
        for risk in risks:
            lines.append(f"- {risk}")
        lines.append("")

    return ("\n".join(lines).strip() + "\n").encode("utf-8")
