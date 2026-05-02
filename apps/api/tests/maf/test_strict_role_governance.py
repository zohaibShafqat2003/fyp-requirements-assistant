from maf.runner import (
    _ba_domain_role_flow_policy_report,
    _ba_strict_role_audit,
    _dedupe_trimmed_roles,
)


def _finance_allowed_roles() -> list[str]:
    return [
        "Customer",
        "Relationship Manager",
        "Branch Teller",
        "Credit Officer",
        "Loan Operations Officer",
        "Risk Manager",
        "Compliance Officer",
        "Internal Auditor",
        "Finance Admin",
    ]


def test_user_roles_preserved_over_aliases():
    allowed = _dedupe_trimmed_roles(_finance_allowed_roles())
    assert "Compliance Officer" in allowed
    assert "Auditor" not in allowed


def test_auditor_blocked_when_not_allowed():
    stories = [
        {
            "id": "s1",
            "title": "Auditor Account Restriction",
            "persona": "Auditor",
            "story": "As a Auditor, I want to restrict customer accounts.",
            "flow": ["Open compliance workspace."],
            "ac": ["Only users with the Auditor role can perform this action."],
        }
    ]

    report = _ba_strict_role_audit(stories, _finance_allowed_roles())
    assert int(report["summary"]["blocking_issue_count"]) > 0


def test_loan_officer_mention_blocked_when_not_allowed():
    stories = [
        {
            "id": "s1",
            "title": "Branch Teller Process Application",
            "persona": "Branch Teller",
            "story": "As a Branch Teller, I want to process loan applications.",
            "flow": ["Review application."],
            "ac": ["Only users with the Loan Officer role can initiate application processing."],
        }
    ]

    report = _ba_strict_role_audit(stories, _finance_allowed_roles())
    assert int(report["summary"]["blocking_issue_count"]) > 0


def test_customer_loan_approval_blocked_by_finance_policy():
    stories = [
        {
            "id": "s1",
            "title": "Customer Loan Approval",
            "persona": "Customer",
            "story": "As a Customer, I want to approve loan applications.",
            "flow": ["Open credit workspace.", "Perform loan approval."],
            "ac": ["Customer request for loan approval is validated."],
        }
    ]

    report = _ba_domain_role_flow_policy_report(stories, "finance")
    assert int(report["summary"]["blocking_issue_count"]) == 1


def test_customer_view_loan_status_allowed():
    stories = [
        {
            "id": "s1",
            "title": "Customer View Loan Status",
            "persona": "Customer",
            "story": "As a Customer, I want to view loan status.",
            "flow": ["Open portal.", "View loan status."],
            "ac": ["Only authenticated Customers can view loan status."],
        }
    ]

    report = _ba_domain_role_flow_policy_report(stories, "finance")
    assert int(report["summary"]["blocking_issue_count"]) == 0


def test_customer_loan_approval_blocked_by_ecommerce_policy():
    stories = [
        {
            "id": "s1",
            "title": "Customer Loan Approval",
            "persona": "Customer",
            "story": "As a Customer, I want to perform loan approval.",
            "flow": ["Open approval workspace.", "Perform loan approval."],
            "ac": ["Customer can complete loan approval flow."],
        }
    ]

    report = _ba_domain_role_flow_policy_report(stories, "ecommerce")
    assert int(report["summary"]["blocking_issue_count"]) == 1


def test_ecommerce_customer_checkout_allowed():
    stories = [
        {
            "id": "s1",
            "title": "Customer Checkout",
            "persona": "Customer",
            "story": "As a Customer, I want to checkout and pay for items.",
            "flow": ["Add item to cart.", "Proceed to checkout.", "Complete payment."],
            "ac": ["Order is created after payment authorization."],
        }
    ]

    report = _ba_domain_role_flow_policy_report(stories, "ecommerce")
    assert int(report["summary"]["blocking_issue_count"]) == 0
