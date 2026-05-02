from maf.runner import (
    _ba_actor_mismatch_report,
    _ba_persona_coverage_report,
    _remap_ecommerce_journeys,
    _repair_ecommerce_role_flow_ownership,
)


def _ecommerce_allowed_roles() -> list[str]:
    return [
        "Customer",
        "Seller",
        "Catalog Manager",
        "Warehouse Operator",
        "Delivery Coordinator",
        "Payment Officer",
        "Support Agent",
        "Fraud Analyst",
        "E-commerce Admin",
    ]


def test_ecommerce_customer_refund_approval_repaired_to_payment_officer():
    stories = [
        {
            "id": "s1",
            "title": "Customer Refund Approval",
            "persona": "Customer",
            "story": "As a Customer, I want to execute refund approval workflow steps.",
            "flow": ["Open Returns and Refunds workspace.", "Perform refund approval."],
            "ac": ["Customer request for refund approval is validated."],
            "tags": ["Customer"],
        }
    ]

    fixed, summary = _repair_ecommerce_role_flow_ownership(stories, "ecommerce", _ecommerce_allowed_roles())

    assert fixed[0]["persona"] == "Payment Officer"
    assert int(summary["repaired_count"]) == 1


def test_ecommerce_lab_management_remapped_to_warehouse_operations():
    stories = [
        {
            "id": "s1",
            "title": "Warehouse Operator Updates Inventory",
            "persona": "Warehouse Operator",
            "journey": "lab_management",
            "story": "As a Warehouse Operator, I want to update inventory.",
        }
    ]

    fixed, summary = _remap_ecommerce_journeys(stories, "ecommerce")

    assert fixed[0]["journey"] == "warehouse_operations"
    assert int(summary["remapped"]) == 1


def test_persona_coverage_detects_missing_roles():
    stories = [
        {"persona": "Customer"},
        {"persona": "Seller"},
        {"persona": "Warehouse Operator"},
    ]

    report = _ba_persona_coverage_report(stories, _ecommerce_allowed_roles())

    assert int(report["summary"]["allowed_role_count"]) == 9
    assert int(report["summary"]["used_persona_count"]) == 3
    assert "Payment Officer" in list(report.get("missing_personas") or [])


def test_actor_mismatch_detects_customer_flow_inside_fraud_analyst_story():
    stories = [
        {
            "id": "s1",
            "title": "Fraud Analyst Updates Profile",
            "persona": "Fraud Analyst",
            "flow": [
                "Customer logs into their account.",
                "Customer updates profile information.",
            ],
            "ac": [],
        }
    ]

    report = _ba_actor_mismatch_report(stories, _ecommerce_allowed_roles())

    assert int(report["summary"]["blocking_issue_count"]) == 1


def test_valid_customer_checkout_not_repaired():
    stories = [
        {
            "id": "s1",
            "title": "Customer Completes Checkout",
            "persona": "Customer",
            "story": "As a Customer, I want to complete checkout.",
            "flow": ["Customer confirms order placement."],
            "ac": ["Only Customer can complete checkout."],
            "tags": ["Customer"],
        }
    ]

    fixed, summary = _repair_ecommerce_role_flow_ownership(stories, "ecommerce", _ecommerce_allowed_roles())

    assert fixed[0]["persona"] == "Customer"
    assert int(summary["repaired_count"]) == 0
