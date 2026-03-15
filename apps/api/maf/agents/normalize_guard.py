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
# Maps business-friendly / LLM-invented role names TO brief-defined canonical roles.
# This is the ONLY place role aliasing should happen.  Every entry must be justified.
# Keys are lowercase; values are canonical display-cased role names.
ROLE_ALIAS_MAP: dict[str, str] = {
    # hospital specialties that map to Admin in most briefs
    "billing operator":       "Admin",
    "billing staff":          "Admin",
    "clerk":                  "Admin",
    "compliance officer":     "Auditor",
    "it admin":               "Admin",
    "it administrator":       "Admin",
    "system":                 "Admin",
    # lab / clinical specialties → explicit roles when in brief, otherwise map to Staff
    "lab technician":         "Staff",
    "pharmacist":             "Staff",
    "nurse":                  "Staff",
    # generic catch-alls
    "staff":                  "Admin",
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

    low = raw.strip().lower()

    _allowed = allowed_personas or CANONICAL_PERSONAS



    # 1. Direct match in allowed list

    if low in _allowed:

        result = _allowed[low]

        return result, result != raw.strip()

    # 1b. Authoritative role alias map fallback.
    role_alias = ROLE_ALIAS_MAP.get(low)
    if role_alias:
        role_alias_key = role_alias.strip().lower()
        if role_alias_key in _allowed:
            logger.info("persona_role_alias_applied: '%s' -> '%s'", raw, _allowed[role_alias_key])
            return _allowed[role_alias_key], True



    # 2. Synonym map → allowed list

    canon_key = _PERSONA_SYNONYMS.get(low)

    if canon_key and canon_key in _allowed:

        logger.info("persona_synonym_applied: '%s' -> '%s'", raw, _allowed[canon_key])

        return _allowed[canon_key], True

    if canon_key:
        # If a synonym points to a persona that's not in the current allowed set,
        # attempt one more remap through ROLE_ALIAS_MAP (e.g. billing operator -> admin).
        for candidate in (canon_key, CANONICAL_PERSONAS.get(canon_key, "").strip().lower()):
            if not candidate:
                continue
            role_alias = ROLE_ALIAS_MAP.get(candidate)
            if not role_alias:
                continue
            role_alias_key = role_alias.strip().lower()
            if role_alias_key in _allowed:
                logger.info(
                    "persona_synonym_then_role_alias_applied: '%s' -> '%s'",
                    raw,
                    _allowed[role_alias_key],
                )
                return _allowed[role_alias_key], True



    # 3. Substring containment (e.g. "Senior Doctor" → "Doctor")

    for allowed_low, allowed_canon in _allowed.items():

        if allowed_low in low or low in allowed_low:

            return allowed_canon, True



    # 4. No silent fallback — log and return raw unchanged.

    logger.warning("persona_unresolved_no_fallback: '%s' not in allowed set", raw)

    return raw, False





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

    # Build allowed map — normalise the caller-supplied personas through the

    # synonym map so that AF-SA-invented names like "Admin" or "Front Desk Staff"

    # get merged into their canonical bucket before being used as the filter.

    _allowed: dict[str, str]

    if allowed_personas:

        _raw = {p.strip().lower(): p.strip() for p in allowed_personas if p.strip()}

        _allowed = {}

        for low, display in _raw.items():

            canon_key = _PERSONA_SYNONYMS.get(low)

            if canon_key and canon_key in CANONICAL_PERSONAS:

                # Map to canonical form (e.g. "admin" → "staff" → "Staff")

                _allowed[canon_key] = CANONICAL_PERSONAS[canon_key]

            elif low in CANONICAL_PERSONAS:

                _allowed[low] = CANONICAL_PERSONAS[low]

            else:

                # Keep as-is (domain-specific persona not in synonym map)

                _allowed[low] = display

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

