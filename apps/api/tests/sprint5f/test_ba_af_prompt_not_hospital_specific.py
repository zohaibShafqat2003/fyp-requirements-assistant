"""Sprint 5F — Assert AF BA prompt is domain-agnostic (no hardcoded hospital terms)."""
from __future__ import annotations

from af.agents.business_analyst import BusinessAnalystAFAgent
import af.runtime as af_runtime

HOSPITAL_TERMS = {
    "patient", "nurse", "doctor", "hospital", "clinical", "triage", "pharmacy",
    "admission", "discharge", "emergency",
}

ECOMMERCE_BRIEF = {
    "title": "E-Commerce Platform",
    "scope": "Online retail with product catalog, cart, checkout, and order tracking.",
    "roles": ["Customer", "Vendor", "Warehouse Staff", "Support Agent"],
}

ECOMMERCE_CONTEXT = {
    "domain": "E-Commerce",
    "core_journeys": ["product_browsing", "checkout", "order_tracking", "returns"],
    "key_personas": ["Customer", "Vendor", "Warehouse Staff"],
}


def test_prompt_does_not_hardcode_hospital_terms_for_ecommerce():
    agent = BusinessAnalystAFAgent(runtime_module=af_runtime)
    messages = agent.build_messages(
        brief=ECOMMERCE_BRIEF,
        context_pack=ECOMMERCE_CONTEXT,
        domain_pack={"domain": "E-Commerce"},
        rich_roles=None,
        rich_capabilities=None,
    )

    all_text = " ".join(m.get("content", "") for m in messages).lower()
    found_terms = [t for t in HOSPITAL_TERMS if t in all_text]
    assert not found_terms, (
        f"Prompt must not contain hospital-specific terms for an ecommerce project. "
        f"Found: {found_terms}"
    )


def test_prompt_includes_provided_journey_ids():
    agent = BusinessAnalystAFAgent(runtime_module=af_runtime)
    messages = agent.build_messages(
        brief=ECOMMERCE_BRIEF,
        context_pack=ECOMMERCE_CONTEXT,
        domain_pack=None,
        rich_roles=None,
        rich_capabilities=None,
    )

    all_text = " ".join(m.get("content", "") for m in messages)
    for journey in ECOMMERCE_CONTEXT["core_journeys"]:
        assert journey in all_text, f"Journey '{journey}' must appear in the prompt"


def test_prompt_includes_anti_generic_rules():
    agent = BusinessAnalystAFAgent(runtime_module=af_runtime)
    messages = agent.build_messages(
        brief=ECOMMERCE_BRIEF,
        context_pack=ECOMMERCE_CONTEXT,
        domain_pack=None,
        rich_roles=None,
        rich_capabilities=None,
    )

    all_text = " ".join(m.get("content", "") for m in messages).lower()
    assert "anti-generic" in all_text or "generic" in all_text, (
        "Prompt must include anti-generic guidance (Sprint 5F requirement)"
    )
