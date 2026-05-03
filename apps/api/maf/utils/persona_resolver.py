from __future__ import annotations

import re


def normalize_role(value: str) -> str:
    """Lowercase and collapse non-alphanumeric runs to single spaces."""
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()


# Alias map: normalized raw → normalized canonical candidate
_ROLE_ALIASES: dict[str, str] = {
    "admin": "hospital admin",
    "hospital administrator": "hospital admin",
    "physician": "doctor",
    "gp": "doctor",
    "nurse practitioner": "nurse",
    "data protection officer": "data protection officer dpo",
    "dpo": "data protection officer dpo",
    "claims officer": "welfare officer",
    "welfare": "welfare officer",
    "billing officer": "billing officer",
    "billing staff": "billing officer",
    "supply chain": "supply chain manager",
    "surgical lead": "surgical coordinator",
    "surgery lead": "surgical coordinator",
    "lab tech": "lab technician",
    "radiographer": "radiologist",
}

# Domain keyword → ordered list of candidate role names (title-case, as they appear in allowed_roles)
_HOSPITAL_KEYWORD_RULES: list[tuple[str, list[str]]] = [
    ("zakat",        ["Welfare Officer", "Hospital Admin", "Patient"]),
    ("sehat",        ["Welfare Officer", "Hospital Admin", "Patient"]),
    ("claim",        ["Welfare Officer", "Hospital Admin", "Patient"]),
    ("welfare",      ["Welfare Officer", "Hospital Admin"]),
    ("dicom",        ["Radiologist", "Lab Technician", "Doctor"]),
    ("radiology",    ["Radiologist", "Lab Technician", "Doctor"]),
    ("pacs",         ["Radiologist", "Doctor"]),
    ("ris",          ["Radiologist", "Doctor"]),
    ("critical",     ["Lab Technician", "Doctor", "Nurse"]),
    ("alert",        ["Lab Technician", "Doctor", "Nurse"]),
    ("narcotic",     ["Pharmacist", "Hospital Admin"]),
    ("dispensing",   ["Pharmacist", "Doctor"]),
    ("controlled",   ["Pharmacist", "Hospital Admin"]),
    ("allergy",      ["Pharmacist", "Doctor", "Nurse"]),
    ("sterile",      ["Supply Chain Manager", "Surgical Coordinator"]),
    ("supply",       ["Supply Chain Manager", "Surgical Coordinator"]),
    ("stock",        ["Supply Chain Manager", "Pharmacist"]),
    ("reorder",      ["Supply Chain Manager", "Pharmacist"]),
    ("surgical",     ["Surgical Coordinator", "Doctor", "Nurse"]),
    ("theatre",      ["Surgical Coordinator", "Doctor", "Nurse"]),
    ("ot ",          ["Surgical Coordinator", "Doctor", "Nurse"]),
    ("unauthorized", ["Data Protection Officer (DPO)", "Auditor", "Hospital Admin"]),
    ("hipaa",        ["Auditor", "Data Protection Officer (DPO)"]),
    ("privacy",      ["Data Protection Officer (DPO)", "Auditor"]),
    ("compliance",   ["Auditor", "Data Protection Officer (DPO)", "Hospital Admin"]),
    ("audit",        ["Auditor", "Hospital Admin"]),
    ("roster",       ["Hospital Admin", "Surgical Coordinator"]),
    ("attendance",   ["Hospital Admin"]),
    ("payroll",      ["Hospital Admin"]),
    ("lis",          ["Lab Technician", "Doctor"]),
    ("specimen",     ["Lab Technician"]),
    ("discharge",    ["Doctor", "Nurse", "Receptionist"]),
    ("consent",      ["Doctor", "Patient", "Hospital Admin"]),
    ("appointment",  ["Receptionist", "Patient", "Doctor"]),
    ("triage",       ["Nurse", "Doctor"]),
    ("vitals",       ["Nurse", "Doctor"]),
    ("prescription", ["Doctor", "Pharmacist"]),
    ("registration", ["Receptionist", "Patient"]),
]

_FINANCE_KEYWORD_RULES: list[tuple[str, list[str]]] = [
    ("kyc",         ["Compliance Officer", "Customer", "Risk Manager"]),
    ("aml",         ["Compliance Officer", "Risk Manager", "Auditor"]),
    ("loan",        ["Loan Officer", "Branch Manager", "Customer"]),
    ("ledger",      ["Accountant", "Finance Officer", "Auditor"]),
    ("transaction", ["Teller", "Customer", "Operations Officer"]),
    ("fraud",       ["Risk Manager", "Compliance Officer", "Auditor"]),
    ("investment",  ["Relationship Manager", "Customer"]),
]

_ECOMMERCE_KEYWORD_RULES: list[tuple[str, list[str]]] = [
    ("checkout",   ["Customer", "Buyer"]),
    ("payment",    ["Customer", "Buyer"]),
    ("refund",     ["Support Agent", "Customer", "Admin"]),
    ("return",     ["Support Agent", "Customer", "Seller"]),
    ("inventory",  ["Warehouse Staff", "Seller", "Admin"]),
    ("seller",     ["Seller", "Admin"]),
    ("delivery",   ["Delivery Partner", "Support Agent"]),
]

_SCHOOL_KEYWORD_RULES: list[tuple[str, list[str]]] = [
    ("admission",  ["Admission Officer", "Student", "School Admin"]),
    ("fee",        ["Accountant", "Student", "School Admin"]),
    ("exam",       ["Teacher", "Exam Controller", "Student"]),
    ("attendance", ["Teacher", "Student"]),
    ("grade",      ["Teacher", "Student"]),
]

_DOMAIN_RULES: dict[str, list[tuple[str, list[str]]]] = {
    "hospital": _HOSPITAL_KEYWORD_RULES,
    "finance":  _FINANCE_KEYWORD_RULES,
    "ecommerce": _ECOMMERCE_KEYWORD_RULES,
    "school":   _SCHOOL_KEYWORD_RULES,
}


def resolve_to_selected_role(raw: str, selected_roles: list[str]) -> str | None:
    """Map a raw persona name to one of the selected roles.

    Tries exact (normalized) match first, then alias map, then None.
    """
    raw_norm = normalize_role(raw)
    selected_by_norm = {normalize_role(r): r for r in selected_roles}

    if raw_norm in selected_by_norm:
        return selected_by_norm[raw_norm]

    alias_target = _ROLE_ALIASES.get(raw_norm)
    if alias_target and alias_target in selected_by_norm:
        return selected_by_norm[alias_target]

    return None


def choose_allowed_persona_for_flow(
    *,
    domain: str,
    flow: str,
    journey: str,
    allowed_roles: list[str],
    journey_persona_map: dict[str, list[str]] | None = None,
) -> str | None:
    """Select the best persona from allowed_roles for a given flow and journey.

    Checks domain keyword rules first, then journey_persona_map hints, then
    falls back to allowed_roles[0].  Always returns a role that is in
    allowed_roles (or None if allowed_roles is empty).
    """
    if not allowed_roles:
        return None

    text = normalize_role(f"{flow} {journey}")

    rules = _DOMAIN_RULES.get(domain, [])
    for keyword, candidates in rules:
        if normalize_role(keyword) in text:
            for candidate in candidates:
                resolved = resolve_to_selected_role(candidate, allowed_roles)
                if resolved:
                    return resolved

    # Fall back to journey_persona_map hints
    for candidate in list((journey_persona_map or {}).get(journey, []) or []):
        resolved = resolve_to_selected_role(candidate, allowed_roles)
        if resolved:
            return resolved

    return allowed_roles[0]
