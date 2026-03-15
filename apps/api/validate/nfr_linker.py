# -*- coding: utf-8 -*-
"""
Auto-link stories to compliance NFR IDs based on journey and story keywords.

NFR catalogue (domain-agnostic; hospital-specific IDs follow a stable scheme):

  NFR-AUD-001    Audit Logging        — all state-mutating / critical ops must emit
                                        immutable, timestamped audit log entries.
  NFR-CONF-001   Data Confidentiality — any operation that reads/writes patient or
                                        personal data must enforce confidentiality.
  NFR-RETAIN-001 Data Retention       — archive, export, and report flows must respect
                                        the data-retention policy (default 7 years).
  NFR-SECAPI-001 Secure API           — all API-facing flows require authentication,
                                        TLS 1.2+, and input validation.
  NFR-RBAC-001   Role-Based Access    — access to every resource is enforced by the
                                        caller's role; no privilege escalation.

Usage:
    from validate.nfr_linker import auto_link_nfrs
    stories = auto_link_nfrs(stories, constraints=brief.get("constraints", []))
"""

from __future__ import annotations

import re
from typing import Any

# ── Stable NFR IDs ────────────────────────────────────────────────────────────
NFR_AUDIT = "NFR-AUD-001"
NFR_CONFIDENTIALITY = "NFR-CONF-001"
NFR_RETENTION = "NFR-RETAIN-001"
NFR_SECURE_API = "NFR-SECAPI-001"
NFR_RBAC = "NFR-RBAC-001"

ALL_NFR_IDS: list[str] = [
    NFR_AUDIT,
    NFR_CONFIDENTIALITY,
    NFR_RETENTION,
    NFR_SECURE_API,
    NFR_RBAC,
]

# ── Journey → NFR mapping ─────────────────────────────────────────────────────
# Any journey whose id *contains* any of the keys below gets the listed NFRs.
_JOURNEY_NFR_MAP: list[tuple[str, list[str]]] = [
    ("patient",         [NFR_CONFIDENTIALITY, NFR_RBAC, NFR_AUDIT]),
    ("clinical",        [NFR_CONFIDENTIALITY, NFR_AUDIT, NFR_RBAC]),
    ("prescription",    [NFR_CONFIDENTIALITY, NFR_AUDIT]),
    ("record",          [NFR_CONFIDENTIALITY, NFR_RETENTION, NFR_AUDIT]),
    ("lab",             [NFR_CONFIDENTIALITY, NFR_AUDIT]),
    ("billing",         [NFR_AUDIT, NFR_RBAC, NFR_SECURE_API]),
    ("payment",         [NFR_AUDIT, NFR_RBAC, NFR_SECURE_API]),
    ("invoice",         [NFR_AUDIT, NFR_RBAC]),
    ("identity",        [NFR_RBAC, NFR_AUDIT, NFR_SECURE_API]),
    ("access",          [NFR_RBAC, NFR_AUDIT]),
    ("auth",            [NFR_RBAC, NFR_SECURE_API]),
    ("report",          [NFR_RETENTION, NFR_RBAC]),
    ("audit",           [NFR_AUDIT, NFR_RETENTION]),
    ("archive",         [NFR_RETENTION, NFR_AUDIT]),
    ("data_retention",  [NFR_RETENTION, NFR_AUDIT]),
    ("appointment",     [NFR_CONFIDENTIALITY, NFR_RBAC]),
    ("integration",     [NFR_SECURE_API, NFR_AUDIT]),
    ("third_party",     [NFR_SECURE_API, NFR_AUDIT]),
    ("pharmacy",        [NFR_CONFIDENTIALITY, NFR_AUDIT]),
    ("admin",           [NFR_RBAC, NFR_AUDIT]),
    ("user_management", [NFR_RBAC, NFR_AUDIT]),
]

# ── Story text keyword → NFR mapping ─────────────────────────────────────────
_KEYWORD_NFR_MAP: list[tuple[str, list[str]]] = [
    (r"\bdelete\b",       [NFR_AUDIT]),
    (r"\bremove\b",       [NFR_AUDIT]),
    (r"\bexport\b",       [NFR_RETENTION, NFR_RBAC]),
    (r"\bdownload\b",     [NFR_RETENTION, NFR_RBAC]),
    (r"\bencrypt\b",      [NFR_CONFIDENTIALITY, NFR_SECURE_API]),
    (r"\bpassword\b",     [NFR_RBAC, NFR_SECURE_API]),
    (r"\btoken\b",        [NFR_RBAC, NFR_SECURE_API]),
    (r"\bpermission\b",   [NFR_RBAC]),
    (r"\brole\b",         [NFR_RBAC]),
    (r"\bpayment\b",      [NFR_AUDIT, NFR_SECURE_API]),
    (r"\brefund\b",       [NFR_AUDIT, NFR_SECURE_API]),
    (r"\bconfidential\b", [NFR_CONFIDENTIALITY]),
    (r"\bprivacy\b",      [NFR_CONFIDENTIALITY]),
    (r"\bpii\b",          [NFR_CONFIDENTIALITY]),
    (r"\bretain\b",       [NFR_RETENTION]),
    (r"\barchive\b",      [NFR_RETENTION]),
    (r"\bapi\b",          [NFR_SECURE_API]),
    (r"\bwebhook\b",      [NFR_SECURE_API]),
]

# ── Constraint text → NFR mapping ─────────────────────────────────────────────
_CONSTRAINT_NFR_MAP: list[tuple[str, list[str]]] = [
    ("audit",         [NFR_AUDIT]),
    ("tamper",        [NFR_AUDIT]),
    ("log",           [NFR_AUDIT]),
    ("confidential",  [NFR_CONFIDENTIALITY]),
    ("privacy",       [NFR_CONFIDENTIALITY]),
    ("pii",           [NFR_CONFIDENTIALITY]),
    ("encrypt",       [NFR_CONFIDENTIALITY, NFR_SECURE_API]),
    ("retain",        [NFR_RETENTION]),
    ("archive",       [NFR_RETENTION]),
    ("rbac",          [NFR_RBAC]),
    ("role-based",    [NFR_RBAC]),
    ("least-privil",  [NFR_RBAC]),
    ("tls",           [NFR_SECURE_API]),
    ("https",         [NFR_SECURE_API]),
    ("secure api",    [NFR_SECURE_API]),
    ("authenticat",   [NFR_RBAC, NFR_SECURE_API]),
    ("authoriz",      [NFR_RBAC]),
]


def _nfrs_from_journey(journey: str) -> set[str]:
    """Return NFR IDs triggered by a journey ID."""
    j_lower = (journey or "").lower()
    result: set[str] = set()
    for keyword, nfr_ids in _JOURNEY_NFR_MAP:
        if keyword in j_lower:
            result.update(nfr_ids)
    return result


def _nfrs_from_text(text: str) -> set[str]:
    """Return NFR IDs triggered by keywords found in story text."""
    t_lower = (text or "").lower()
    result: set[str] = set()
    for pattern, nfr_ids in _KEYWORD_NFR_MAP:
        if re.search(pattern, t_lower):
            result.update(nfr_ids)
    return result


def _nfrs_from_constraints(constraints: list[Any]) -> set[str]:
    """Return NFR IDs triggered by brief constraints."""
    combined = " ".join(str(c).lower() for c in (constraints or []))
    result: set[str] = set()
    for keyword, nfr_ids in _CONSTRAINT_NFR_MAP:
        if keyword in combined:
            result.update(nfr_ids)
    return result


def auto_link_nfrs(
    stories: list[dict[str, Any]],
    constraints: list[Any] | None = None,
) -> list[dict[str, Any]]:
    """
    For each story, merge auto-derived NFR IDs into its ``linked_nfr_ids`` list.

    Sources (union of):
    1. Journey-based NFRs (from ``story["journey"]``)
    2. Story-text keyword NFRs (from title + story string)
    3. Brief-constraint NFRs (shared across all stories)

    Constraint NFRs are applied **selectively**: only when the story's journey
    or text has at least one keyword hit.  This prevents "over-linking" where
    every story gets the full set of constraint-derived NFRs.

    Existing values in ``linked_nfr_ids`` are preserved; only new IDs are added.
    The result list is sorted for stable output.

    Args:
        stories:     List of story dicts (mutable — modified in-place *and* returned).
        constraints: Optional list of constraint strings from the project brief.

    Returns:
        The same list (modified in-place) for convenient chaining.
    """
    constraint_nfrs: set[str] = _nfrs_from_constraints(constraints or [])

    for story in stories:
        journey = str(story.get("journey") or "")
        title = str(story.get("title") or "")
        story_text = str(story.get("story") or "")

        # Story-specific NFRs (from journey + text keywords)
        journey_nfrs = _nfrs_from_journey(journey)
        text_nfrs = _nfrs_from_text(title + " " + story_text)
        story_specific_nfrs: set[str] = journey_nfrs | text_nfrs

        # Only apply constraint NFRs when the story already has at least one
        # specific NFR hit.  This prevents uniform over-linking.
        if story_specific_nfrs:
            # Intersect constraint NFRs with the NFR *categories* already hit,
            # so we reinforce existing links but don't spray unrelated ones.
            story_nfrs = story_specific_nfrs | (constraint_nfrs & _related_nfrs(story_specific_nfrs))
        else:
            story_nfrs = set()  # no specific hit → no NFRs assigned

        if not story_nfrs:
            continue

        # Merge with existing linked_nfr_ids
        existing: list[str] = list(story.get("linked_nfr_ids") or [])
        merged: set[str] = set(existing) | story_nfrs
        story["linked_nfr_ids"] = sorted(merged)

    return stories


# ── NFR relatedness helper ────────────────────────────────────────────────────
# Two NFRs are "related" if they share a category prefix (e.g. RBAC + SECAPI
# are both access-adjacent).  We use a simple grouping:
_NFR_GROUPS: dict[str, set[str]] = {
    "access": {NFR_RBAC, NFR_SECURE_API},
    "data":   {NFR_CONFIDENTIALITY, NFR_RETENTION},
    "ops":    {NFR_AUDIT},
}


def _related_nfrs(nfr_ids: set[str]) -> set[str]:
    """Return the set of NFR IDs related to any ID in *nfr_ids*."""
    result: set[str] = set(nfr_ids)
    for _group in _NFR_GROUPS.values():
        if nfr_ids & _group:
            result |= _group
    return result


def check_nfr_over_linking(
    stories: list[dict[str, Any]],
    threshold: float = 0.80,
) -> str | None:
    """Detect if too many stories share the exact same linked_nfr_ids set.

    Returns a warning string if > threshold fraction of stories have identical
    NFR sets, or None if the distribution is healthy.
    """
    if not stories:
        return None

    from collections import Counter
    nfr_signatures: list[str] = []
    for s in stories:
        ids = sorted(str(i) for i in (s.get("linked_nfr_ids") or []))
        nfr_signatures.append("|".join(ids))

    counter = Counter(nfr_signatures)
    most_common_sig, most_common_count = counter.most_common(1)[0]
    ratio = most_common_count / len(stories)

    if ratio > threshold and most_common_sig:  # exclude empty signatures
        return (
            f"NFR over-linking: {most_common_count}/{len(stories)} stories "
            f"({ratio:.0%}) share identical linked_nfr_ids={most_common_sig.split('|')}. "
            f"Consider more targeted linking."
        )
    return None
