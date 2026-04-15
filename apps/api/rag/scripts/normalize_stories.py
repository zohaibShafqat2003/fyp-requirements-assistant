from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from rag.glossary import load_domain_glossary

from rag.scripts._pipeline_common import (
    REQUIRED_FIELDS,
    canonicalize_domain,
    completeness_score,
    derive_tags,
    ensure_dirs,
    ensure_list_of_strings,
    extract_story_parts,
    is_generic_persona,
    is_low_information,
    make_content_signature,
    normalize_persona,
    normalize_whitespace,
    parse_jsonl,
    persona_allowed,
    resolve_raw_input,
    synthesize_title,
    top_templates,
    write_jsonl,
)


_GLOSSARY_CACHE: dict[str, Any] = {}
_TOKEN_RE = re.compile(r"[a-z0-9_]+")


CANONICAL_JOURNEYS: dict[str, list[str]] = {
    "hospital": [
        "opd_consultation",
        "emergency_intake",
        "inpatient_admission_discharge",
        "diagnostics_lab",
        "pharmacy_dispense",
        "billing_insurance",
        "bed_ward_transfer",
        "followup_referral",
        "approvals_compliance",
        "grievance_support",
    ],
    "finance": [
        "account_opening",
        "account_management",
        "loan_application",
        "loan_underwriting",
        "payment_processing",
        "transaction_monitoring",
        "customer_support",
        "compliance_audit",
        "reporting_reconciliation",
        "fraud_review",
    ],
    "ecommerce": [
        "browse_search",
        "cart_checkout",
        "payment",
        "order_fulfillment",
        "returns_refunds",
        "inventory_management",
        "seller_operations",
        "customer_support",
        "promotions_pricing",
        "order_tracking",
    ],
}


CANONICAL_PERSONAS: dict[str, list[str]] = {
    "hospital": [
        "Patient",
        "Doctor",
        "Nurse",
        "Receptionist",
        "Lab Technician",
        "Pharmacist",
        "Billing Officer",
        "Hospital Admin",
    ],
    "finance": [
        "Customer",
        "Relationship Manager",
        "Loan Officer",
        "Compliance Officer",
        "Finance Admin",
        "Operations Analyst",
        "Auditor",
    ],
    "ecommerce": [
        "Customer",
        "Seller",
        "Warehouse Staff",
        "Customer Support Agent",
        "Store Admin",
        "Inventory Manager",
    ],
}


JOURNEY_ALIASES: dict[str, dict[str, str]] = {
    "hospital": {
        "opd": "opd_consultation",
        "appointment_management": "opd_consultation",
        "inpatient": "inpatient_admission_discharge",
        "ipd": "inpatient_admission_discharge",
        "labs": "diagnostics_lab",
        "lab_management": "diagnostics_lab",
        "pharmacy": "pharmacy_dispense",
        "billing": "billing_insurance",
        "transaction_processing": "billing_insurance",
        "audit_and_compliance": "approvals_compliance",
        "compliance": "approvals_compliance",
        "patient_onboarding": "opd_consultation",
        "record_management": "approvals_compliance",
    },
    "finance": {
        "lending": "loan_application",
        "finance_compliance": "compliance_audit",
        "repayment": "account_management",
        "reconciliation": "reporting_reconciliation",
        "fraud_detection": "fraud_review",
    },
    "ecommerce": {
        "browsing": "browse_search",
        "checkout": "cart_checkout",
        "postpurchase": "returns_refunds",
        "post_purchase": "returns_refunds",
        "shipping": "order_fulfillment",
    },
}


PERSONA_ALIASES: dict[str, dict[str, str]] = {
    "hospital": {
        "healthcare provider": "Doctor",
        "medical staff": "Nurse",
        "caregiver": "Nurse",
        "admin": "Hospital Admin",
        "hospital administrator": "Hospital Admin",
        "front desk": "Receptionist",
        "clerk": "Receptionist",
        "lab assistant": "Lab Technician",
        "lab tech": "Lab Technician",
    },
    "finance": {
        "account holder": "Customer",
        "bank customer": "Customer",
        "advisor": "Relationship Manager",
        "relationship officer": "Relationship Manager",
        "underwriter": "Loan Officer",
        "analyst": "Operations Analyst",
        "finance manager": "Finance Admin",
        "admin": "Finance Admin",
    },
    "ecommerce": {
        "shopper": "Customer",
        "buyer": "Customer",
        "merchant": "Seller",
        "vendor": "Seller",
        "support": "Customer Support Agent",
        "support agent": "Customer Support Agent",
        "admin": "Store Admin",
        "warehouse operator": "Warehouse Staff",
    },
}


JOURNEY_TITLE_HINTS: dict[str, str] = {
    "opd_consultation": "Schedule and complete outpatient consultation",
    "emergency_intake": "Triage and register emergency patient intake",
    "inpatient_admission_discharge": "Manage inpatient admission and discharge",
    "diagnostics_lab": "Record diagnostic test workflow and publish results",
    "pharmacy_dispense": "Validate prescription and dispense medication",
    "billing_insurance": "Verify claim and settle billing payment",
    "bed_ward_transfer": "Assign bed and process ward transfer",
    "followup_referral": "Plan follow-up and referral handoff",
    "approvals_compliance": "Capture approvals and compliance audit evidence",
    "grievance_support": "Log grievance and resolve support case",
    "account_opening": "Verify KYC and activate customer account",
    "account_management": "Update account profile and repayment status",
    "loan_application": "Capture loan request and supporting documents",
    "loan_underwriting": "Assess credit risk and finalize underwriting decision",
    "payment_processing": "Authorize payment and reconcile settlement",
    "transaction_monitoring": "Monitor transactions and flag suspicious activity",
    "customer_support": "Resolve customer support case with audit trail",
    "compliance_audit": "Run compliance checks and publish audit report",
    "reporting_reconciliation": "Reconcile ledger and produce reporting summary",
    "fraud_review": "Investigate fraud alert and record disposition",
    "browse_search": "Browse catalog and refine product search",
    "cart_checkout": "Validate cart and complete checkout",
    "payment": "Authorize ecommerce payment and confirm order",
    "order_fulfillment": "Pick, pack, and dispatch customer order",
    "returns_refunds": "Process return request and issue refund",
    "inventory_management": "Update stock and prevent oversell",
    "seller_operations": "Manage seller listings and order operations",
    "promotions_pricing": "Apply promotion rules and pricing updates",
    "order_tracking": "Track shipment and notify delivery status",
}


GENERIC_TITLE_TOKENS = {
    "handling",
    "management",
    "workflow",
    "workflows",
    "improvement",
    "compliance",
    "safety",
    "quality",
    "system updates",
    "record access",
}

GENERIC_TITLE_PHRASES = {
    "patient care handling",
    "medical information processing",
    "system updates",
    "care workflow",
    "care management",
}

GENERIC_TITLE_SUFFIXES = {
    "for safety",
    "for compliance",
    "for care improvement",
    "for quality",
    "for efficiency",
    "for optimization",
}

CONCRETE_ACTION_TERMS = {
    "view",
    "access",
    "report",
    "prescribe",
    "dispense",
    "schedule",
    "reschedule",
    "cancel",
    "book",
    "assign",
    "track",
    "verify",
    "validate",
    "approve",
    "authorize",
    "audit",
    "triage",
    "admit",
    "discharge",
    "transfer",
    "submit",
}

CONCRETE_OBJECT_TERMS = {
    "record",
    "records",
    "record access",
    "lab",
    "result",
    "results",
    "specimen",
    "sample",
    "diagnostic",
    "prescription",
    "medication",
    "appointment",
    "consultation",
    "invoice",
    "billing",
    "claim",
    "insurance",
    "consent",
    "privacy",
    "authorization",
    "audit log",
    "access log",
    "referral",
    "ward",
    "bed",
    "pharmacy",
}


JOURNEY_TITLE_PATTERNS: dict[str, tuple[str, str]] = {
    "opd_consultation": ("Schedule", "outpatient consultation"),
    "emergency_intake": ("Triage", "emergency intake"),
    "inpatient_admission_discharge": ("Manage", "inpatient admission and discharge"),
    "diagnostics_lab": ("Record", "diagnostic order and test result workflow"),
    "pharmacy_dispense": ("Validate", "prescription and medication dispense"),
    "billing_insurance": ("Verify", "billing claim and insurance settlement"),
    "bed_ward_transfer": ("Assign", "bed and ward transfer"),
    "followup_referral": ("Coordinate", "follow-up referral handoff"),
    "approvals_compliance": ("Capture", "compliance approval and audit evidence"),
    "grievance_support": ("Resolve", "patient grievance and support case"),
    "account_opening": ("Verify", "KYC and account activation"),
    "account_management": ("Update", "account profile and repayment status"),
    "loan_application": ("Capture", "loan request and eligibility details"),
    "loan_underwriting": ("Assess", "loan underwriting risk decision"),
    "payment_processing": ("Authorize", "payment and settlement flow"),
    "transaction_monitoring": ("Monitor", "transaction risk and suspicious alerts"),
    "customer_support": ("Resolve", "customer support request"),
    "compliance_audit": ("Publish", "compliance audit review"),
    "reporting_reconciliation": ("Reconcile", "ledger and reporting records"),
    "fraud_review": ("Investigate", "fraud alert and case disposition"),
    "browse_search": ("Refine", "product browse and catalog search"),
    "cart_checkout": ("Validate", "cart checkout and order placement"),
    "payment": ("Authorize", "ecommerce payment confirmation"),
    "order_fulfillment": ("Dispatch", "order fulfillment workflow"),
    "returns_refunds": ("Process", "return request and refund"),
    "inventory_management": ("Update", "inventory stock and availability"),
    "seller_operations": ("Manage", "seller listing and operations"),
    "promotions_pricing": ("Apply", "promotion rules and pricing update"),
    "order_tracking": ("Track", "order shipment and delivery status"),
}


_DEFAULT_BUSINESS_OBJECT_BY_JOURNEY: dict[str, str] = {
    "opd_consultation": "appointment",
    "emergency_intake": "patient record",
    "inpatient_admission_discharge": "bed",
    "diagnostics_lab": "lab result",
    "pharmacy_dispense": "prescription",
    "billing_insurance": "insurance claim",
    "bed_ward_transfer": "bed",
    "followup_referral": "report",
    "approvals_compliance": "patient record",
    "grievance_support": "report",
    "account_opening": "account",
    "account_management": "account",
    "loan_application": "loan application",
    "loan_underwriting": "loan application",
    "payment_processing": "payment",
    "transaction_monitoring": "transaction",
    "customer_support": "support ticket",
    "compliance_audit": "report",
    "reporting_reconciliation": "report",
    "fraud_review": "fraud alert",
    "browse_search": "product",
    "cart_checkout": "cart",
    "payment": "payment",
    "order_fulfillment": "order",
    "returns_refunds": "refund",
    "inventory_management": "inventory",
    "seller_operations": "seller listing",
    "promotions_pricing": "product",
    "order_tracking": "shipment",
}


def _get_glossary(domain: str):
    if domain not in _GLOSSARY_CACHE:
        _GLOSSARY_CACHE[domain] = load_domain_glossary(domain)
    return _GLOSSARY_CACHE[domain]


def _extract_glossary_keywords(domain: str, text: str, max_terms: int = 14) -> list[str]:
    dom = _get_glossary(domain).get_domain(domain) or {}
    canonicals = dom.get("canonicals") or {}
    matched: list[str] = []
    hay = (text or "").strip().lower()
    tokens = set(_TOKEN_RE.findall(hay))

    for canonical, payload in sorted(canonicals.items()):
        c = str(canonical).strip().lower()
        if not c:
            continue
        if c in hay or c in tokens:
            matched.append(c)
            continue
        for syn in payload.get("synonyms") or []:
            s = str(syn).strip().lower()
            if not s:
                continue
            if s in hay or s in tokens:
                matched.append(c)
                break

    for verb in sorted(str(v).strip().lower() for v in (dom.get("verbs") or [])):
        if verb and (verb in hay or verb in tokens):
            matched.append(verb)

    # Keep deterministic unique order and cap.
    out: list[str] = []
    for term in matched:
        if term not in out:
            out.append(term)
        if len(out) >= max_terms:
            break
    return out


def _canonicalize_journey(domain: str, journey: str) -> str:
    raw = normalize_whitespace(journey).lower().replace(" ", "_")
    if not raw:
        return ""
    mapped = JOURNEY_ALIASES.get(domain, {}).get(raw, raw)
    if mapped in CANONICAL_JOURNEYS.get(domain, []):
        return mapped
    return ""


def _canonicalize_persona(domain: str, persona: str) -> str:
    raw = normalize_whitespace(persona).lower()
    if not raw:
        return ""
    aliases = PERSONA_ALIASES.get(domain, {})
    mapped = aliases.get(raw)
    if mapped:
        return mapped

    for canonical in CANONICAL_PERSONAS.get(domain, []):
        if raw == canonical.lower():
            return canonical
    return ""


def _normalize_quality_tier(value: str) -> str:
    raw = normalize_whitespace(value).lower()
    if raw in {"gold", "silver", "bronze"}:
        return raw
    return "silver"


def _is_generic_title(title: str) -> bool:
    low = normalize_whitespace(title).lower()
    if not low:
        return True
    words = low.split()

    has_generic_phrase = any(phrase in low for phrase in GENERIC_TITLE_PHRASES)
    has_generic_suffix = any(low.endswith(suffix) for suffix in GENERIC_TITLE_SUFFIXES)
    generic_token_hits = sum(1 for tok in GENERIC_TITLE_TOKENS if tok in low)
    has_concrete_object = any(term in low for term in CONCRETE_OBJECT_TERMS)
    has_concrete_action = any(re.search(rf"\b{re.escape(term)}\b", low) for term in CONCRETE_ACTION_TERMS)

    # Specific action + object titles should be preserved.
    if has_concrete_action and has_concrete_object:
        return False

    if len(words) <= 3:
        return True

    if has_generic_phrase or has_generic_suffix:
        return True

    return generic_token_hits >= 2 and not has_concrete_object


def _extract_object_terms(text: str) -> set[str]:
    low = normalize_whitespace(text).lower()
    if not low:
        return set()
    return {term for term in CONCRETE_OBJECT_TERMS if term in low}


def _has_strong_opd_evidence(text: str) -> bool:
    low = normalize_whitespace(text).lower()
    if not low:
        return False
    return any(tok in low for tok in ["appointment", "consult", "consultation", "outpatient", "opd", "walk-in", "reschedule"])


def _extract_action_target(text: str) -> tuple[str | None, str | None]:
    src = normalize_whitespace(text)
    low = src.lower()
    if not low:
        return None, None

    action_priority = [
        "validate",
        "verify",
        "record",
        "capture",
        "process",
        "review",
        "approve",
        "resolve",
        "track",
        "monitor",
        "update",
        "schedule",
        "dispatch",
    ]
    target_priority = [
        "insurance claim",
        "patient record",
        "diagnostic result",
        "lab order",
        "prescription",
        "medication",
        "appointment",
        "billing invoice",
        "kyc document",
        "loan application",
        "fraud alert",
        "checkout",
        "inventory",
        "return request",
        "refund",
        "shipment",
        "support ticket",
    ]

    action = next((a for a in action_priority if a in low), None)
    target = next((t for t in target_priority if t in low), None)
    return action, target


def _extract_action(text: str) -> str:
    low = normalize_whitespace(text).lower()
    if not low:
        return ""
    action_priority = [
        "record",
        "verify",
        "approve",
        "schedule",
        "assign",
        "view",
        "review",
        "capture",
        "process",
        "resolve",
        "track",
        "monitor",
        "update",
    ]
    return next((a for a in action_priority if re.search(rf"\b{re.escape(a)}\b", low)), "")


def _extract_business_object(text: str) -> str:
    low = normalize_whitespace(text).lower()
    if not low:
        return ""
    candidates = [
        "insurance claim",
        "patient record",
        "appointment",
        "lab result",
        "diagnostic result",
        "lab order",
        "prescription",
        "invoice",
        "bed",
        "report",
        "order",
        "cart",
        "payment",
        "transaction",
        "account",
        "product",
        "catalog",
        "seller listing",
        "support ticket",
        "inventory",
        "billing invoice",
        "kyc document",
        "loan application",
        "fraud alert",
        "checkout",
        "inventory",
        "return request",
        "refund",
        "shipment",
        "support ticket",
    ]
    return next((c for c in candidates if c in low), "")


def is_generic_story(text: str, title: str) -> bool:
    low_text = normalize_whitespace(text).lower()
    low_title = normalize_whitespace(title).lower()

    generic_patterns = [
        "handle patient care",
        "manage health data",
        "process medical information",
        "ensure compliance",
        "improve efficiency",
        "enhance care quality",
        "perform operations",
    ]

    tokens = low_text.split()
    if len(tokens) < 10:
        return True

    if any(p in low_text for p in generic_patterns):
        return True

    action_words = [
        "view",
        "record",
        "assign",
        "verify",
        "approve",
        "schedule",
        "search",
        "browse",
        "checkout",
        "pay",
        "purchase",
        "order",
        "track",
        "return",
        "refund",
        "ship",
        "dispatch",
        "update",
        "manage",
        "review",
        "process",
    ]
    has_action = any(re.search(rf"\b{re.escape(a)}\b", low_text) for a in action_words)
    has_object = bool(_extract_object_terms(low_text))
    if not has_action and not has_object:
        return True

    # If title is itself generic and text is weakly specific, treat as generic.
    if _is_generic_title(low_title):
        object_hits = _extract_object_terms(low_text)
        if len(object_hits) <= 1:
            return True

    return False


def improve_title(record: dict[str, Any], evidence_text: str) -> str:
    title = normalize_whitespace(record.get("title") or "")
    if not title:
        return ""

    source_title = normalize_whitespace(record.get("original_title") or title)

    # Preserve already specific titles and only rewrite low-signal original variants.
    if not _is_generic_title(source_title):
        return title

    action = _extract_action(f"{title} {evidence_text}")
    business_object = normalize_whitespace(record.get("business_object") or "")

    if action and business_object:
        return f"{action.capitalize()} {business_object}"

    return title


def _extract_story_role(story_text: str) -> str:
    low = normalize_whitespace(story_text).lower()
    if not low:
        return ""
    match = re.search(r"\bas an?\s+([a-z][a-z0-9\s\-]{1,50})\b", low)
    if not match:
        return ""
    role = normalize_whitespace(match.group(1))
    # Trim common continuation tokens to keep role extraction stable.
    role = re.split(r"\bi want to\b|\bwho\b|\bwith\b|\bso that\b", role, maxsplit=1)[0].strip()
    return role


def _story_quality_reasons(story_text: str, business_object: str) -> list[str]:
    low = normalize_whitespace(story_text).lower()
    if not low:
        return ["missing_role", "missing_action", "missing_object", "missing_outcome"]

    reasons: list[str] = []
    if any(
        phrase in low
        for phrase in [
            "as a staff member",
            "as a user",
            "as an admin",
            "as a person",
            "as someone",
        ]
    ):
        reasons.append("generic_story_template")

    role = _extract_story_role(low)
    if not role:
        reasons.append("missing_role")
    elif is_generic_persona(role):
        reasons.append("generic_story_template")

    if not _extract_action(low):
        reasons.append("missing_action")

    if not normalize_whitespace(business_object):
        reasons.append("missing_object")

    has_outcome = any(
        marker in f" {low} "
        for marker in [" so that ", " in order to ", " thereby ", " ensuring ", " which allows "]
    )
    if not has_outcome:
        # Allow richer stories with explicit acceptance criteria even if they miss classic outcome phrasing.
        token_count = len(low.split())
        has_outcome = token_count >= 24
    if not has_outcome:
        reasons.append("missing_outcome")

    return reasons


def _rewrite_title(domain: str, title: str, journey: str, persona: str, evidence_text: str) -> str:
    # Deterministic rewrite only when title is low-signal.
    normalized_title = normalize_whitespace(title)
    if not _is_generic_title(normalized_title):
        return normalized_title

    evidence = normalize_whitespace(evidence_text)
    if len(evidence) < 40:
        return normalized_title

    original_objects = _extract_object_terms(normalized_title)
    evidence_objects = _extract_object_terms(evidence)
    if original_objects and not (original_objects & evidence_objects):
        return normalized_title

    action, target = _extract_action_target(evidence)
    if action and target:
        if journey == "opd_consultation" and not _has_strong_opd_evidence(evidence):
            return normalized_title
        if original_objects:
            rewritten_objects = _extract_object_terms(target)
            if rewritten_objects and not (rewritten_objects & original_objects):
                return normalized_title
        return f"{action.title()} {target} for {journey.replace('_', ' ')}"

    pattern = JOURNEY_TITLE_PATTERNS.get(journey)
    if pattern:
        if journey == "opd_consultation" and not _has_strong_opd_evidence(evidence):
            return normalized_title
        verb, obj = pattern
        return f"{verb} {obj}"

    hint = JOURNEY_TITLE_HINTS.get(journey)
    if hint and len(evidence) > 30:
        if journey == "opd_consultation" and not _has_strong_opd_evidence(evidence):
            return normalized_title
        return hint

    fallback_persona = persona or (CANONICAL_PERSONAS.get(domain, ["Operations User"])[0])
    return f"Support {fallback_persona} workflow for {journey or 'core operations'}"


_JOURNEY_RULES: dict[str, list[tuple[str, list[str]]]] = {
    "hospital": [
        (
            "approvals_compliance",
            [
                "rbac",
                "access control",
                "audit",
                "consent",
                "compliance",
                "authorization",
                "authorize",
                "privacy",
                "record access",
                "access log",
            ],
        ),
        ("diagnostics_lab", ["critical value", "lab", "specimen", "sample", "diagnostic", "test", "result", "report"]),
        ("pharmacy_dispense", ["pharmacy", "prescription", "dispense", "medication", "drug"]),
        ("billing_insurance", ["billing", "invoice", "claim", "insurance", "payment", "settlement", "preauth", "charges"]),
        ("bed_ward_transfer", ["bed transfer", "ward transfer", "transfer ward", "shift ward", "bed assignment"]),
        ("followup_referral", ["followup", "follow-up", "referral", "revisit", "aftercare"]),
        ("emergency_intake", ["emergency", "triage", "urgent", "stabilize", "er", "casualty"]),
        ("inpatient_admission_discharge", ["admit", "admission", "discharge", "ward", "ipd", "bed"]),
        ("grievance_support", ["grievance", "complaint", "patient support", "helpdesk", "support case"]),
        ("opd_consultation", ["appointment", "schedule", "reschedule", "consult", "consultation", "outpatient", "opd", "walk-in"]),
    ],
    "finance": [
        ("account_opening", ["open account", "kyc", "onboarding", "identity verification"]),
        ("account_management", ["account management", "account profile", "repayment", "installment", "balance"]),
        ("loan_underwriting", ["underwriting", "credit score", "risk assessment", "eligibility"]),
        ("loan_application", ["loan", "loan request", "borrow", "credit application"]),
        ("payment_processing", ["payment", "transfer", "settlement", "disburse"]),
        ("transaction_monitoring", ["transaction", "monitor", "flag", "suspicious", "fraud"]),
        ("compliance_audit", ["compliance", "audit", "regulatory", "policy"]),
        ("reporting_reconciliation", ["statement", "report", "reconcile", "ledger"]),
        ("fraud_review", ["fraud review", "fraud investigation", "case disposition"]),
        ("customer_support", ["support", "complaint", "dispute", "help", "service request"]),
    ],
    "ecommerce": [
        ("browse_search", ["browse", "search", "catalog", "discover"]),
        ("cart_checkout", ["cart", "basket", "checkout", "place order"]),
        ("payment", ["payment", "pay", "authorize", "transaction"]),
        ("order_fulfillment", ["fulfillment", "pack", "ship", "dispatch", "warehouse"]),
        ("order_tracking", ["track", "tracking", "shipment status", "delivery status"]),
        ("returns_refunds", ["return", "refund", "exchange", "rma"]),
        ("inventory_management", ["inventory", "stock", "restock", "availability"]),
        ("seller_operations", ["seller", "merchant", "listing", "catalog update", "seller portal"]),
        ("promotions_pricing", ["discount", "coupon", "promo", "pricing"]),
        ("customer_support", ["support", "ticket", "help", "service case"]),
    ],
}


_PERSONA_RULES: dict[str, list[tuple[str, list[str]]]] = {
    "hospital": [
        ("Doctor", ["doctor", "clinical note", "diagnose", "prescribe"]),
        ("Nurse", ["nurse", "vitals", "bedside", "care notes"]),
        ("Receptionist", ["front desk", "check-in", "register patient", "appointment desk"]),
        ("Lab Technician", ["lab", "sample", "test result", "diagnostic"]),
        ("Pharmacist", ["pharmacy", "dispense", "medication", "prescription"]),
        ("Billing Officer", ["billing", "invoice", "insurance claim", "payment"]),
        ("Hospital Admin", ["admin", "audit", "compliance", "master data"]),
        ("Patient", ["patient portal", "book appointment", "view results", "my record"]),
    ],
    "finance": [
        ("Loan Officer", ["loan", "underwriting", "eligibility", "disburse"]),
        ("Compliance Officer", ["compliance", "regulatory", "audit", "kyc"]),
        ("Operations Analyst", ["reconcile", "statement", "ledger", "operations"]),
        ("Auditor", ["audit trail", "audit", "internal control"]),
        ("Relationship Manager", ["relationship", "portfolio", "customer success"]),
        ("Finance Admin", ["finance admin", "admin console", "master data", "configuration"]),
        ("Customer", ["customer", "account holder", "bank customer", "client"]),
    ],
    "ecommerce": [
        ("Customer", ["shopper", "customer", "checkout", "cart", "order tracking"]),
        ("Seller", ["seller", "merchant", "catalog update", "listing"]),
        ("Warehouse Staff", ["warehouse", "pack", "dispatch", "inventory"]),
        ("Customer Support Agent", ["support", "ticket", "return", "refund"]),
        ("Store Admin", ["store admin", "pricing", "promotion", "policy"]),
        ("Inventory Manager", ["stock", "restock", "inventory", "availability"]),
    ],
}


def _count_hint_matches(hay: str, hints: list[str]) -> int:
    score = 0
    for hint in hints:
        if not hint or hint not in hay:
            continue
        # Multi-word hints are more specific, so give them higher deterministic weight.
        score += 2 if " " in hint else 1
    return score


def _resolve_with_precedence(rules: list[tuple[str, list[str]]], hay: str) -> str | None:
    # Stable deterministic precedence: highest match count first, then rule order.
    best_target: str | None = None
    best_score = 0
    for target, hints in rules:
        score = _count_hint_matches(hay, hints)
        if score > best_score:
            best_score = score
            best_target = target
    return best_target if best_score > 0 else None


def _infer_journey(domain: str, existing: str, text: str) -> str:
    canonical_existing = _canonicalize_journey(domain, existing)
    if canonical_existing:
        return canonical_existing

    hay = (text or "").lower()
    if domain == "hospital":
        # "clinical-care" and similar broad labels are intentionally not treated as canonical;
        # infer from specific evidence before allowing OPD.
        resolved = _resolve_with_precedence(_JOURNEY_RULES.get(domain, []), hay)
        if resolved:
            return resolved

        # Deterministic fallback for hospital: avoid defaulting all broad records into OPD.
        if any(tok in hay for tok in ["record", "access", "audit", "consent", "compliance", "privacy", "authorization"]):
            return "approvals_compliance"
        if any(tok in hay for tok in ["appointment", "outpatient", "consult", "opd", "walk-in", "reschedule"]):
            return "opd_consultation"
        return "approvals_compliance"

    if domain == "finance":
        if any(p in hay for p in ["fraud investigation", "case disposition", "manual fraud review"]):
            return "fraud_review"

    resolved = _resolve_with_precedence(_JOURNEY_RULES.get(domain, []), hay)
    if resolved:
        return resolved
    # Last-resort deterministic fallback keeps metadata non-null.
    fallback = {
        "hospital": "opd_consultation",
        "finance": "account_management",
        "ecommerce": "browse_search",
    }
    return fallback.get(domain, "general")


def _infer_persona(domain: str, existing: str, text: str) -> str:
    canonical_existing = _canonicalize_persona(domain, existing)
    if canonical_existing:
        return canonical_existing

    hay = (text or "").lower()
    resolved = _resolve_with_precedence(_PERSONA_RULES.get(domain, []), hay)
    if resolved:
        return resolved
    fallback = {
        "hospital": "Hospital Admin",
        "finance": "Operations Analyst",
        "ecommerce": "Customer",
    }
    return fallback.get(domain, "General User")


def _normalize_one(line_no: int, raw: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None, dict[str, Any] | None]:
    original_domain = str(raw.get("domain") or "").strip()
    domain = canonicalize_domain(original_domain)
    if not domain:
        return None, {
            "line": line_no,
            "reason_codes": ["invalid_domain"],
            "original_domain": original_domain,
            "record": raw,
        }, None

    raw_story = normalize_whitespace(raw.get("story") or "")
    raw_body = normalize_whitespace(raw.get("body") or "")
    raw_title = normalize_whitespace(raw.get("title") or "")
    raw_persona = normalize_whitespace(raw.get("persona") or "")

    has_story_style = "as a" in normalize_whitespace((raw_story or raw_body)).lower()
    missing_core_raw = not raw_title or not raw_persona or not raw_body
    thin = bool(has_story_style and missing_core_raw)

    record = dict(raw)
    record["body"] = normalize_whitespace(record.get("body") or record.get("story") or "")
    record["story"] = normalize_whitespace(record.get("story") or record.get("body") or "")
    record["title"] = normalize_whitespace(record.get("title") or "")
    record["original_title"] = normalize_whitespace(record.get("title") or "")
    record["persona"] = normalize_whitespace(record.get("persona") or "")
    record["journey"] = normalize_whitespace(record.get("journey") or "")
    record["source"] = normalize_whitespace(record.get("source") or "")
    record["acceptance_criteria"] = ensure_list_of_strings(record.get("acceptance_criteria"))
    record["process_flow"] = ensure_list_of_strings(record.get("process_flow"))

    derived_fields = {
        "title": False,
        "persona": False,
        "journey": False,
        "business_objective": False,
        "business_object": False,
        "tags": False,
        "keywords": False,
        "acceptance_criteria": False,
    }

    persona_from_story, want_clause, sothat_clause = extract_story_parts(record.get("story") or record.get("body") or "")

    if thin and not record["persona"] and persona_from_story:
        record["persona"] = persona_from_story
        derived_fields["persona"] = True

    if thin and not record["title"]:
        generated_title = synthesize_title(want_clause)
        if generated_title:
            record["title"] = generated_title
            derived_fields["title"] = True

    if thin and not normalize_whitespace(record.get("business_objective", "")) and sothat_clause:
        record["business_objective"] = sothat_clause
        derived_fields["business_objective"] = True

    record["domain"] = domain
    inference_text = " ".join(
        [
            record.get("title") or "",
            record.get("body") or "",
            " ".join(record.get("acceptance_criteria") or []),
            " ".join(record.get("tags") or []),
            record.get("journey") or "",
        ]
    )
    inferred_persona = _infer_persona(domain, record.get("persona") or "", inference_text)
    if normalize_whitespace(record.get("persona") or "") != inferred_persona:
        derived_fields["persona"] = True
    record["persona"] = inferred_persona

    inferred_journey = _infer_journey(domain, record.get("journey") or "", inference_text)
    if normalize_whitespace(record.get("journey") or "") != inferred_journey:
        derived_fields["journey"] = True
    record["journey"] = inferred_journey

    rewritten_title = _rewrite_title(
        domain,
        record.get("title") or "",
        record["journey"],
        record["persona"],
        inference_text,
    )
    if normalize_whitespace(record.get("title") or "") != rewritten_title:
        derived_fields["title"] = True
    record["title"] = rewritten_title

    keywords = _extract_glossary_keywords(domain, inference_text)
    record["keywords"] = keywords
    if keywords:
        derived_fields["keywords"] = True

    business_object = _extract_business_object(inference_text)
    if not business_object:
        business_object = _DEFAULT_BUSINESS_OBJECT_BY_JOURNEY.get(record["journey"], "")
    if normalize_whitespace(record.get("business_object") or "") != business_object:
        derived_fields["business_object"] = bool(business_object)
    record["business_object"] = business_object

    strengthened_title = improve_title(record, inference_text)
    if normalize_whitespace(record.get("title") or "") != strengthened_title:
        derived_fields["title"] = True
    record["title"] = strengthened_title

    record["tags"] = derive_tags(
        domain=domain,
        journey=record["journey"],
        title=record["title"],
        body=record["body"],
        existing=ensure_list_of_strings(record.get("tags")),
    )
    if not ensure_list_of_strings(raw.get("tags")):
        derived_fields["tags"] = True

    if thin and not record["acceptance_criteria"]:
        record["acceptance_criteria"] = []
        derived_fields["acceptance_criteria"] = False

    source_quality = "thin" if thin else "rich"
    schema_variant = "story_only" if thin else "canonical"
    schema_repair_variant = "story_only_repaired" if thin else "canonical"

    reason_invalid: list[str] = []
    reason_low_quality: list[str] = []

    for field in REQUIRED_FIELDS:
        value = record.get(field)
        missing = value is None or (not isinstance(value, list) and str(value).strip() == "")
        if missing:
            reason_invalid.append(f"missing_{field}")

    persona_norm = normalize_persona(record.get("persona"))
    if is_generic_persona(persona_norm):
        reason_low_quality.append("generic_persona")
    elif not persona_allowed(domain, persona_norm):
        reason_low_quality.append("persona_not_allowlisted")

    if not record.get("title"):
        reason_low_quality.append("title_generation_failed")
    if is_low_information(record):
        reason_low_quality.append("low_information")
    if is_generic_story(record.get("story") or record.get("body") or "", record.get("title") or ""):
        reason_low_quality.append("generic_story")
    if not normalize_whitespace(record.get("business_object") or ""):
        reason_low_quality.append("business_object_missing")

    quality_reasons = _story_quality_reasons(record.get("story") or record.get("body") or "", record.get("business_object") or "")
    reason_low_quality.extend(quality_reasons)

    # Thin repaired stories can be indexed as silver unless they trigger hard quality failures.
    hard_low_quality_reasons = {
        "generic_persona",
        "persona_not_allowlisted",
        "title_generation_failed",
        "low_information",
        "generic_story",
        "business_object_missing",
        "missing_role",
        "missing_action",
        "missing_object",
        "missing_outcome",
    }
    hard_failures = sorted(set(reason_low_quality).intersection(hard_low_quality_reasons))

    normalized = {
        "schema_version": "story-corpus/v2",
        "id": normalize_whitespace(record.get("id") or ""),
        "domain": domain,
        "journey": record["journey"],
        "persona": record["persona"],
        "agent": normalize_whitespace(record.get("agent") or "ba"),
        "kind": normalize_whitespace(record.get("kind") or "story"),
        "original_title": normalize_whitespace(record.get("original_title") or record.get("title") or ""),
        "title": record["title"],
        "summary": normalize_whitespace(record.get("summary") or record.get("business_objective") or record.get("body") or ""),
        "story_text": record["story"] or record["body"],
        "body": record["body"],
        "story": record["story"],
        "business_objective": normalize_whitespace(record.get("business_objective") or ""),
        "business_object": normalize_whitespace(record.get("business_object") or ""),
        "module": normalize_whitespace(record.get("module") or ""),
        "capability_group": normalize_whitespace(record.get("capability_group") or ""),
        "process_flow": record["process_flow"],
        "acceptance_criteria": record["acceptance_criteria"],
        "tags": record["tags"],
        "source": record["source"],
        "doc_kind": normalize_whitespace(record.get("doc_kind") or "user_story"),
        "keywords": keywords,
        "quality_tier": _normalize_quality_tier(str(record.get("quality_tier") or "")),
        "source_quality": source_quality,
        "schema_variant": schema_variant,
        "schema_repair_variant": schema_repair_variant,
        "derived_fields": derived_fields,
        "content_signature": make_content_signature(
            record["title"],
            record["body"],
            record["acceptance_criteria"],
        ),
    }
    normalized["completeness_score"] = completeness_score(normalized)

    if reason_invalid:
        return None, {
            "line": line_no,
            "reason_codes": sorted(set(reason_invalid)),
            "record": normalized,
        }, None

    if hard_failures:
        low = {
            "line": line_no,
            "reason_codes": hard_failures,
            "record": normalized,
        }
        normalized["indexable"] = False
        return normalized, None, low

    normalized["indexable"] = True
    return normalized, None, None


def run_normalize(input_path: Path, output_dir: Path) -> dict[str, Any]:
    rows = parse_jsonl(input_path)

    normalized_rows: list[dict[str, Any]] = []
    quarantine_schema: list[dict[str, Any]] = []
    quarantine_invalid: list[dict[str, Any]] = []
    quarantine_low_quality: list[dict[str, Any]] = []

    for line_no, obj, err in rows:
        if err or obj is None:
            quarantine_schema.append({"line": line_no, "reason_codes": [err or "schema_error"]})
            continue
        normalized, invalid, low = _normalize_one(line_no, obj)
        if invalid:
            quarantine_invalid.append(invalid)
            continue
        if normalized:
            normalized_rows.append(normalized)
        if low:
            quarantine_low_quality.append(low)

    normalized_path = output_dir / "all.normalized.jsonl"
    invalid_path = output_dir / "quarantine.invalid.jsonl"
    low_path = output_dir / "quarantine.low_quality.jsonl"
    schema_path = output_dir / "quarantine.schema.jsonl"

    write_jsonl(normalized_path, normalized_rows)
    write_jsonl(invalid_path, quarantine_invalid)
    write_jsonl(low_path, quarantine_low_quality)
    write_jsonl(schema_path, quarantine_schema)

    domain_before = Counter(str((obj or {}).get("domain") or "").strip().lower() for _, obj, _ in rows if obj)
    domain_after = Counter(r["domain"] for r in normalized_rows)
    persona_by_domain: dict[str, Counter] = {}
    for r in normalized_rows:
        persona_by_domain.setdefault(r["domain"], Counter())[r["persona"].lower() or "<empty>"] += 1

    signatures = [r["content_signature"] for r in normalized_rows if r.get("indexable")]
    signature_counts = Counter(signatures)
    exact_dups = sum(v - 1 for v in signature_counts.values() if v > 1)
    exact_dup_ratio = (exact_dups / max(1, len(signatures)))

    report = {
        "input": str(input_path),
        "rows_total": len(rows),
        "rows_normalized": len(normalized_rows),
        "rows_indexable": sum(1 for r in normalized_rows if r.get("indexable")),
        "quarantine_invalid": len(quarantine_invalid),
        "quarantine_low_quality": len(quarantine_low_quality),
        "quarantine_schema": len(quarantine_schema),
        "missing_field_counts": {
            field: sum(1 for q in quarantine_invalid if f"missing_{field}" in q.get("reason_codes", []))
            for field in REQUIRED_FIELDS
        },
        "empty_persona_count": sum(1 for r in normalized_rows if not r.get("persona")),
        "persona_distribution_per_domain": {
            d: [{"persona": p, "count": c} for p, c in counter.most_common(20)]
            for d, counter in persona_by_domain.items()
        },
        "exact_duplicate_ratio": round(exact_dup_ratio, 6),
        "near_duplicate_ratio": None,
        "domain_distribution_before": dict(sorted(domain_before.items())),
        "domain_distribution_after": dict(sorted(domain_after.items())),
        "top_repeated_title_templates": top_templates(normalized_rows, "title", top_n=20),
        "top_repeated_body_templates": top_templates(normalized_rows, "body", top_n=20),
        "top_repeated_process_flow_templates": top_templates(normalized_rows, "process_flow", top_n=20),
        "top_repeated_acceptance_templates": top_templates(normalized_rows, "acceptance_criteria", top_n=20),
    }

    (output_dir / "audit_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize mixed story corpus into canonical schema")
    parser.add_argument("--input", type=str, default=None, help="Path to raw JSONL")
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(Path(__file__).resolve().parents[1] / "data" / "normalized"),
        help="Output directory for normalized artifacts",
    )
    args = parser.parse_args()

    ensure_dirs()
    input_path = resolve_raw_input(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    report = run_normalize(input_path, output_dir)
    print(json.dumps({"ok": True, "rows_normalized": report["rows_normalized"], "output_dir": str(output_dir)}, indent=2))


if __name__ == "__main__":
    main()
