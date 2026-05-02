# -*- coding: utf-8 -*-
"""

BA Normalization Guard — single source of truth for post-BA canonicalization.



Runs in the runner immediately after BA output (both AF and deterministic).

Normalises:

  1. Journey fields  → canonical SA journey IDs  (via synonym map)

  2. Persona fields  → canonical DDA persona set  (via synonym map + hard clamp)

  3. Story text      → rewrite "As a <raw>" to match canonical persona



Returns a NormalizationResult with the cleaned stories and audit-grade

run_warnings listing every mapping that occurred.

"""



from __future__ import annotations

import logging



import re

from dataclasses import dataclass, field

from typing import Any



from maf.agents.system_analyst import canonicalize_journeys

logger = logging.getLogger(__name__)




# ── Phase 4: Authoritative role alias map ─────────────────────────────────────
# One-way mapping from aliases/legacy labels to canonical role labels.
# IMPORTANT: never map canonical business roles to generic roles.
# Keys are lowercase; values are canonical display-cased role names.
ROLE_ALIAS_MAP: dict[str, str] = {
    # hospital admin aliases
    "admin":                 "Hospital Admin",
    "hospital admin":        "Hospital Admin",
    "hospital administrator": "Hospital Admin",
    "system admin":          "Hospital Admin",
    "system administrator":  "Hospital Admin",
    # front-desk aliases
    "clerk":                 "Receptionist",
    "front desk":            "Receptionist",
    "front desk clerk":      "Receptionist",
    "front desk staff":      "Receptionist",
    "registration clerk":    "Receptionist",
    # role-specific aliases
    "billing clerk":         "Billing Operator",
    "billing staff":         "Billing Operator",
    "finance officer":       "Billing Operator",
    "cashier":               "Billing Operator",
    "accounts clerk":        "Billing Operator",
    "lab assistant":         "Lab Technician",
    "laboratory technician": "Lab Technician",
    "lab tech":              "Lab Technician",
    # cross-domain generic labels (preserve meaning)
    "administrator":         "Admin",
    "it admin":              "Admin",
    "it administrator":      "Admin",
    "staff member":          "Staff",
    "hospital staff":        "Staff",
    # Do not collapse user-provided "Compliance Officer" to "Auditor".
}

DOMAIN_ROLE_ALIAS_OVERRIDES: dict[str, dict[str, set[str]]] = {
    "hospital": {
        "Hospital Admin": {
            "admin",
            "administrator",
            "hospital admin",
            "hospital administrator",
            "system admin",
            "system administrator",
            "it admin",
            "it administrator",
        },
        "Receptionist": {
            "clerk",
            "receptionist",
            "front desk",
            "front desk clerk",
            "front desk staff",
            "registration clerk",
            "front office",
        },
    }
}

# ── Canonical persona vocabulary ──────────────────────────────────────────────

# The "blessed" set shared across DDA factory, BA, UIUX, Validator.

# Keys must be lowercase.  Values are the display-cased canonical form.

CANONICAL_PERSONAS: dict[str, str] = {

    "patient":            "Patient",

    "doctor":             "Doctor",

    "clerk":              "Clerk",

    "staff":              "Staff",

    "lab technician":     "Lab Technician",

    "billing operator":   "Billing Operator",

    "admin":              "Admin",

    "pharmacist":         "Pharmacist",

    "nurse":              "Nurse",

    "compliance officer": "Compliance Officer",

    "auditor":            "Auditor",

    # ── school domain ─────────────────────────────────────────────────────────

    "student":            "Student",

    "teacher":            "Teacher",

    "schooladmin":        "SchoolAdmin",

    # ── ecommerce domain ──────────────────────────────────────────────────────

    "customer":           "Customer",

    "seller":             "Seller",

    "support":            "Support",

}



# ── Persona synonym map ───────────────────────────────────────────────────────

# Maps LLM-invented persona strings → canonical persona key (lowercase).

_PERSONA_SYNONYMS: dict[str, str] = {

    # hospital admin drift — preserve Admin as distinct role

    "administrator":           "admin",

    "system administrator":    "admin",

    "system admin":            "admin",

    "sysadmin":                "admin",

    "hospital admin":          "admin",

    "hospital administrator":  "admin",

    "it admin":                "admin",

    "it administrator":        "admin",

    "operations manager":      "admin",
    "system":                  "admin",

    # clerk drift

    "receptionist":            "clerk",

    "front desk":              "clerk",

    "front desk clerk":        "clerk",

    "front desk staff":        "clerk",

    "front desk officer":      "clerk",

    "front office":            "clerk",

    "registration clerk":      "clerk",

    "medical records clerk":   "clerk",

    "records clerk":           "clerk",

    "data entry clerk":        "clerk",

    # nurse / pharmacist — preserve as distinct roles

    "ward nurse":              "nurse",

    "head nurse":              "nurse",

    "dispensing pharmacist":   "pharmacist",

    "chief pharmacist":        "pharmacist",

    # lab drift

    "lab assistant":           "lab technician",

    "laboratory technician":   "lab technician",

    "lab tech":                "lab technician",

    "lab scientist":           "lab technician",

    "pathologist":             "lab technician",

    # billing drift

    "billing clerk":           "billing operator",

    "billing staff":           "billing operator",

    "finance officer":         "billing operator",

    "cashier":                 "billing operator",

    "accountant":              "billing operator",

    "accounts clerk":          "billing operator",
    "healthcare staff":        "admin",
    "staff member":            "admin",
    "hospital staff":          "admin",

    # generic user → keep as-is; domain fallback handles mapping

    # (previously hardcoded to 'patient', breaks non-hospital domains)

    # school

    "school admin":            "schooladmin",

    "school administrator":    "schooladmin",

    "principal":               "schooladmin",

    "headmaster":              "schooladmin",

    "vice principal":          "schooladmin",

    "instructor":              "teacher",

    "professor":               "teacher",

    "lecturer":                "teacher",

    "pupil":                   "student",

    "learner":                 "student",

    # ecommerce

    "buyer":                   "customer",

    "shopper":                 "customer",

    "merchant":                "seller",

    "vendor":                  "seller",

    "shop owner":              "seller",

    "customer support":        "support",

    "help desk":               "support",

    "support agent":           "support",

    "cs agent":                "support",

}



# Journey alias map — BA/LLM-invented journey names → canonical SA journey IDs.

# These supplement the existing _JOURNEY_SYNONYMS in system_analyst.py.

_JOURNEY_ALIASES: dict[str, str] = {

    "admin_manage_users":                     "identity_and_access_management",

    "admin_user_management":                  "identity_and_access_management",

    "manage_users":                           "identity_and_access_management",

    "user_admin":                             "identity_and_access_management",

    "staff_management":                       "identity_and_access_management",

    # billing drift (AF-SA invented)

    "billing_and_payment":                    "transaction_processing",

    "billing_and_payments":                   "transaction_processing",

    "billing_operator_dashboard_access":      "transaction_processing",

    # lab drift (AF-SA invented)

    "lab_report_entry":                       "lab_management",

    "lab_order_and_result_processing":        "lab_management",

    "lab_test_management":                    "lab_management",

    "lab_results_reporting":                  "lab_management",

    "lab_order_placement":                    "lab_management",

    "lab_result_entry":                       "lab_management",

    # clinical drift (AF-SA invented)

    "doctor_consultation_and_notes":          "clinical_recording",

    "doctor_consultation_and_prescription":   "clinical_recording",

    "consultation_and_prescription":          "clinical_recording",

    "patient_consultation":                   "clinical_recording",

    "doctor_consultation":                    "clinical_recording",

    "doctor_dashboard_access":                "clinical_recording",

    # patient drift (AF-SA invented)

    "patient_record_retrieval":               "record_management",

    "patient_check_in":                       "patient_onboarding",

    "patient_check_out":                      "patient_onboarding",

    "patient_admission":                      "patient_onboarding",

    "patient_discharge":                      "patient_onboarding",

    "opd_registration":                       "patient_onboarding",

    "opd_appointment":                        "appointment_management",

    "doctor_appointment":                     "appointment_management",

    "billing_and_invoicing":                  "transaction_processing",

    "generate_invoice":                       "transaction_processing",

    "billing_generate_invoice":               "transaction_processing",

    "insurance_claim":                        "transaction_processing",

    "pharmacy_dispensing":                     "prescription_management",

    "pharmacy_management":                    "prescription_management",

    "drug_dispensing":                         "prescription_management",

    "medication_dispensing":                   "prescription_management",

    "audit_trail":                            "audit_and_compliance",

    "compliance_management":                  "audit_and_compliance",

    "ward_management":                        "record_management",

    "bed_management":                         "record_management",

    "inventory_management":                   "record_management",

    "system_configuration":                   "system_administration",

    "system_settings":                        "system_administration",

    # school aliases

    "class_management":                       "academics",

    "exam_management":                        "academics",

    "grade_management":                       "academics",

    "student_enrollment":                     "admissions",

    "student_registration":                   "admissions",

    "tuition_payment":                        "fees",

    "fee_management":                         "fees",

    # ecommerce aliases

    "product_search":                         "browsing",

    "product_listing":                        "browsing",

    "shopping_cart":                           "checkout",

    "order_placement":                        "checkout",

    "order_tracking":                         "postpurchase",

    "returns_and_refunds":                    "postpurchase",

}



_AS_A_RE = re.compile(r"^As an?\s+([^,]+),", re.IGNORECASE)


def _norm_role_key(value: str) -> str:
    """Return a comparison-safe key for role matching."""
    return re.sub(r"\s+", " ", str(value or "").strip()).lower()


def _allowed_roles_map(allowed_roles: list[str] | set[str] | tuple[str, ...] | None) -> dict[str, str]:
    """Build case-insensitive lookup map preserving allowed display casing."""
    out: dict[str, str] = {}
    for role in (allowed_roles or []):
        role_s = str(role or "").strip()
        if not role_s:
            continue
        out[_norm_role_key(role_s)] = role_s
    return out


def resolve_persona_to_canonical(
    raw_role: str,
    allowed_roles: list[str] | set[str] | tuple[str, ...] | None = None,
    domain_id: str | None = None,
) -> tuple[str, bool, str]:
    """Resolve a raw role to canonical form, preferring the allowed role catalogue.

    Returns (resolved_role, was_mapped, reason).
    If unresolved under an allowed-role contract, returns the original role unchanged.
    """
    role = str(raw_role or "").strip()
    if not role:
        return "", False, "empty"

    low = _norm_role_key(role)
    allowed_map = _allowed_roles_map(allowed_roles)

    if allowed_map:
        exact = allowed_map.get(low)
        if exact:
            return exact, exact != role, "exact_allowed"

    candidates: list[str] = []

    aliased = ROLE_ALIAS_MAP.get(low)
    if aliased:
        candidates.append(aliased)

    synonym_key = _PERSONA_SYNONYMS.get(low)
    if synonym_key:
        synonym_display = CANONICAL_PERSONAS.get(synonym_key)
        if synonym_display:
            candidates.append(synonym_display)
        synonym_alias = ROLE_ALIAS_MAP.get(_norm_role_key(synonym_key))
        if synonym_alias:
            candidates.append(synonym_alias)

    canonical_display = CANONICAL_PERSONAS.get(low)
    if canonical_display:
        candidates.append(canonical_display)

    domain = _norm_role_key(domain_id or "")
    for preferred_canonical, aliases in DOMAIN_ROLE_ALIAS_OVERRIDES.get(domain, {}).items():
        if low in aliases:
            candidates.insert(0, preferred_canonical)

    deduped: list[str] = []
    seen: set[str] = set()
    for c in candidates:
        c_s = str(c or "").strip()
        if not c_s:
            continue
        ck = _norm_role_key(c_s)
        if ck in seen:
            continue
        seen.add(ck)
        deduped.append(c_s)

    if allowed_map:
        for candidate in deduped:
            matched = allowed_map.get(_norm_role_key(candidate))
            if matched:
                return matched, matched != role, "alias_to_allowed"

        return role, False, "unresolved_not_in_allowed"

    if deduped:
        chosen = deduped[0]
        return chosen, chosen != role, "alias_without_allowed"

    return role, False, "unresolved"





@dataclass

class NormalizationResult:

    """Audit-grade result of the BA normalization guard."""



    stories: list[dict[str, Any]]

    persona_mappings: dict[str, str] = field(default_factory=dict)   # raw → canonical

    journey_mappings: dict[str, str] = field(default_factory=dict)   # raw → canonical

    run_warnings: list[str] = field(default_factory=list)





def _resolve_persona(

    raw: str,

    allowed_personas: dict[str, str] | None = None,

) -> tuple[str, bool]:

    """Map a raw persona string to the canonical persona.



    Returns (canonical_persona, was_mapped).

    """

    _allowed = allowed_personas or CANONICAL_PERSONAS
    resolved, was_mapped, reason = resolve_persona_to_canonical(
        raw_role=raw,
        allowed_roles=list(_allowed.values()),
    )

    if was_mapped:
        logger.info("persona_canonicalized: '%s' -> '%s' reason=%s", raw, resolved, reason)
        return resolved, True

    if reason.startswith("unresolved"):
        low = _norm_role_key(raw)
        # Keep a lenient containment fallback only when it resolves to an allowed canonical role.
        for allowed_canon in _allowed.values():
            allowed_low = _norm_role_key(allowed_canon)
            if allowed_low and (allowed_low in low or low in allowed_low):
                return allowed_canon, allowed_canon != raw.strip()

        logger.warning("persona_unresolved_no_fallback: '%s' not in allowed set", raw)
        return raw, False

    return resolved, False





def _resolve_journey(raw: str) -> tuple[str, bool]:

    """Canonicalize a journey string.



    Returns (canonical_journey, was_mapped).

    """

    # First try the journey alias map

    low = raw.strip().lower().replace(" ", "_").replace("-", "_")

    low = re.sub(r"_+", "_", low).strip("_")



    if low in _JOURNEY_ALIASES:

        return _JOURNEY_ALIASES[low], True



    # Then use the SA canonicalize_journeys (which applies _JOURNEY_SYNONYMS)
    canonical = canonicalize_journeys([raw])
    if canonical and canonical[0] != low:
        return canonical[0], True
    if canonical:
        return canonical[0], False

    return raw, False


def normalize_ba_output(

    stories: list[dict[str, Any]],

    *,

    allowed_personas: list[str] | None = None,

) -> NormalizationResult:

    """Run the BA Normalization Guard on a list of story dicts.



    Modifies stories in-place AND returns a NormalizationResult with audit data.



    Args:

        stories:          List of story dicts (modified in-place).

        allowed_personas: If provided, restricts the allowed persona set

                          (e.g. from context_pack.key_personas).  Falls back

                          to CANONICAL_PERSONAS if not provided.

    """

    # Build allowed map using caller-supplied persona labels as the canonical source.
    _allowed: dict[str, str]
    if allowed_personas:
        _allowed = {
            _norm_role_key(p): str(p).strip()
            for p in allowed_personas
            if str(p).strip()
        }
    else:
        _allowed = dict(CANONICAL_PERSONAS)

    persona_mappings: dict[str, str] = {}
    journey_mappings: dict[str, str] = {}

    for s in stories:

        # ── Persona normalization ─────────────────────────────────────────────

        story_text = str(s.get("story") or "")

        m = _AS_A_RE.match(story_text.strip())

        if m:

            raw_actor = m.group(1).strip()

            canonical, was_mapped = _resolve_persona(raw_actor, _allowed)

            s["persona"] = canonical

            if was_mapped:

                persona_mappings[raw_actor] = canonical

                # Rewrite story text to match

                s["story"] = _AS_A_RE.sub(f"As a {canonical},", story_text.strip(), count=1)

        else:

            raw_persona = str(s.get("persona") or "").strip()

            if raw_persona:

                canonical, was_mapped = _resolve_persona(raw_persona, _allowed)

                s["persona"] = canonical

                if was_mapped:

                    persona_mappings[raw_persona] = canonical



        # ── Journey normalization ─────────────────────────────────────────────

        raw_journey = str(s.get("journey") or "").strip()

        if raw_journey:

            canonical_j, was_mapped_j = _resolve_journey(raw_journey)

            s["journey"] = canonical_j

            if was_mapped_j:

                journey_mappings[raw_journey] = canonical_j



    # ── Build run_warnings ────────────────────────────────────────────────────

    warnings: list[str] = []

    if persona_mappings:

        _pairs = ", ".join(f"'{k}'→'{v}'" for k, v in sorted(persona_mappings.items()))

        warnings.append(f"ba_normalized_personas: {_pairs}")

    if journey_mappings:

        _pairs = ", ".join(f"'{k}'→'{v}'" for k, v in sorted(journey_mappings.items()))

        warnings.append(f"ba_normalized_journeys: {_pairs}")



    return NormalizationResult(

        stories=stories,

        persona_mappings=persona_mappings,

        journey_mappings=journey_mappings,

        run_warnings=warnings,

    )

