from __future__ import annotations

from typing import List, Dict, Any, Set

from validate.models import (
    StoryForValidation,
    GapItem,
    CoverageSummary,
    CoverageResult,
)

# Adjust these imports if your real loaders live elsewhere:
try:
    from dda.loaders import load_ontology, load_journeys  # type: ignore
except Exception:
    # Fallback stubs so module imports do not break if loaders are named differently.
    # You should replace these with the real loader imports.
    def load_ontology(domain: str, version: int = 1) -> Dict[str, Any]:
        return {}

    def load_journeys(domain: str) -> Dict[str, Any]:
        return {"journeys": []}


# A small, fixed NFR category universe. You can move this to YAML later.
NFR_CATEGORIES: List[str] = [
    "performance",
    "security",
    "reliability",
    "availability",
    "usability",
    "scalability",
]


def _normalize(s: str | None) -> str:
    if not s:
        return ""
    return " ".join(s.strip().lower().split())


def _get_journey_ids(ontology_domain: str) -> List[str]:
    """
    Read journey catalog for a domain and return normalized journey IDs.
    """
    journeys_cfg = load_journeys(ontology_domain) or {}
    journeys = journeys_cfg.get("journeys", []) or []
    result: List[str] = []
    for j in journeys:
        jid = j.get("id")
        if not jid:
            continue
        result.append(str(jid).strip())
    return sorted(set(result))


def _get_role_ids_from_ontology(ontology: Dict[str, Any]) -> List[str]:
    """
    Extract role IDs from ontology, if available.
    """
    roles = ontology.get("roles", []) or []
    ids: List[str] = []
    for role in roles:
        rid = role.get("id") or role.get("name")
        if not rid:
            continue
        ids.append(str(rid).strip())
    return sorted(set(ids))


def _collect_story_journeys(stories: List[StoryForValidation]) -> Set[str]:
    journeys_seen: Set[str] = set()
    for s in stories:
        if s.journey:
            journeys_seen.add(s.journey.strip())
    return journeys_seen


def _collect_story_personas(stories: List[StoryForValidation]) -> Set[str]:
    personas_seen: Set[str] = set()
    for s in stories:
        if s.persona:
            personas_seen.add(_normalize(s.persona))
    return personas_seen


def _collect_story_nfr_tags(stories: List[StoryForValidation]) -> Set[str]:
    categories: Set[str] = set()
    for s in stories:
        for tag in s.tags or []:
            t = _normalize(tag)
            if t in NFR_CATEGORIES:
                categories.add(t)
    return categories


def compute_coverage(
    stories: List[StoryForValidation],
    domain: str | None,
    ontology_ref: str | None = None,
) -> CoverageResult:
    """
    Main coverage auditing function.

    Checks:
      - Journeys from domain's journey catalog
      - Roles from ontology
      - NFR categories from tags

    Returns a CoverageResult with summary + gaps.
    """

    # Decide which domain key to use for ontology/journeys
    ontology_domain: str | None = None

    # Prefer ontology_ref like "hospital-v1"
    if ontology_ref:
        try:
            # e.g. "hospital-v1" → "hospital"
            ontology_domain = ontology_ref.split("-")[0].strip()
        except Exception:
            ontology_domain = None

    # Fallback: normalize the provided domain label
    if not ontology_domain and domain:
        norm = _normalize(domain)
        if "hospital" in norm:
            ontology_domain = "hospital"
        elif "school" in norm or "campus" in norm:
            ontology_domain = "school"
        elif "e-comm" in norm or "e-commerce" in norm or "store" in norm or "shop" in norm:
            ontology_domain = "ecommerce"
        else:
            ontology_domain = norm

    # --- Journeys ---
    expected_journeys: List[str] = []
    if ontology_domain:
        expected_journeys = _get_journey_ids(ontology_domain)

    seen_journeys = _collect_story_journeys(stories)
    journeys_covered = (
        sorted(list(seen_journeys.intersection(set(expected_journeys))))
        if expected_journeys
        else sorted(list(seen_journeys))
    )
    journeys_missing = sorted(list(set(expected_journeys) - seen_journeys)) if expected_journeys else []

    # --- Roles from ontology ---
    expected_roles: List[str] = []
    if ontology_domain and ontology_ref:
        # Parse version from ontology_ref, e.g. "hospital-v1" → 1
        version = 1
        try:
            if "-" in ontology_ref:
                suffix = ontology_ref.split("-")[-1]
                if suffix.startswith("v"):
                    version = int(suffix[1:])
        except Exception:
            version = 1

        ontology = load_ontology(ontology_domain, version=version) or {}
        expected_roles = _get_role_ids_from_ontology(ontology)

    seen_personas = _collect_story_personas(stories)

    # A role is considered "covered" if either its id or its name appears
    # as a persona in any story (case-insensitive).
    roles_covered_set: Set[str] = set()
    roles_missing_set: Set[str] = set()

    if expected_roles:
        for rid in expected_roles:
            norm_rid = _normalize(rid)
            covered = False
            for p in seen_personas:
                # Exact match or contains (e.g., "patient" vs "patient user")
                if p == norm_rid or norm_rid in p:
                    covered = True
                    break
            if covered:
                roles_covered_set.add(rid)
            else:
                roles_missing_set.add(rid)

    roles_covered = sorted(list(roles_covered_set))
    roles_missing = sorted(list(roles_missing_set))

    # --- NFR categories from tags ---
    seen_nfr_tags = _collect_story_nfr_tags(stories)
    nfr_covered = sorted(list(seen_nfr_tags))
    nfr_missing = sorted(list(set(NFR_CATEGORIES) - seen_nfr_tags))

    # --- Build gap items ---
    gap_items: List[GapItem] = []

    for j in journeys_missing:
        gap_items.append(
            GapItem(
                type="journey",
                id=j,
                message=f"Journey '{j}' is defined in the domain catalog but has no corresponding user story.",
                severity="high",
            )
        )

    for r in roles_missing:
        gap_items.append(
            GapItem(
                type="role",
                id=r,
                message=f"Role '{r}' appears in the ontology but is not represented in any user story persona.",
                severity="high",
            )
        )

    for nfr in nfr_missing:
        gap_items.append(
            GapItem(
                type="nfr_category",
                id=nfr,
                message=f"NFR category '{nfr}' is not covered by any story tags.",
                severity="medium",
            )
        )

    summary = CoverageSummary(
        journeys_covered=journeys_covered,
        journeys_missing=journeys_missing,
        roles_covered=roles_covered,
        roles_missing=roles_missing,
        nfr_categories_covered=nfr_covered,
        nfr_categories_missing=nfr_missing,
    )

    return CoverageResult(
        summary=summary,
        gaps=gap_items,
    )
