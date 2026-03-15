# -*- coding: utf-8 -*-
"""Cross-domain smoke test: ecommerce + education + HR + finance + generic."""
from maf.agents.leaddev_agent import build_dev_plan
from validate.rules import check_dev_plan_completeness


def _test_domain(domain: str, stories: list[dict], label: str):
    plan = build_dev_plan(
        stories=stories,
        uiux_pack={"screens": []},
        context_pack={"domain": domain},
        domain_pack={"ontology_ref": f"{domain}-v1"},
    )
    eps = plan["api_endpoints"]
    models = plan["data_models"]
    tasks = plan["tasks"]
    nfrs = plan["nfr_controls"]
    methods = set(e["method"] for e in eps)
    model_names = [m["name"] for m in models]
    task_cats = [t["category"] for t in tasks]
    nfr_cats = [n["category"] for n in nfrs]
    w = check_dev_plan_completeness(plan)

    print(f"\n{'='*60}")
    print(f"  DOMAIN: {label} (resolved: {domain})")
    print(f"{'='*60}")
    print(f"  Endpoints: {len(eps)}  Methods: {sorted(methods)}")
    print(f"  Models: {model_names}")
    for m in models:
        field_names = [f["name"] for f in m["fields"]]
        has_del = "deleted_at" in field_names
        has_ver = "version" in field_names
        enc = [f["name"] for f in m["fields"] if any("ENCRYPT" in c for c in f.get("constraints", []))]
        rels = len(m["relations"])
        print(f"    {m['name']}: {len(m['fields'])}f, {rels}r, del={has_del}, ver={has_ver}, enc={enc}")
    print(f"  Tasks: {task_cats}")
    print(f"  NFR cats: {nfr_cats}")
    print(f"  Arch notes: {len(plan['architecture_notes'])}")
    for n in plan["architecture_notes"]:
        print(f"    {n[:90]}")
    print(f"  Deployment: {len(plan['deployment_notes'])}")
    print(f"  Warnings: {len(w)}")
    for x in w:
        print(f"    - {x}")

    # Assertions
    assert "PATCH" in methods, f"{label}: PATCH missing"
    assert "DELETE" in methods, f"{label}: DELETE missing"
    assert any("User" in n or "user" in n.lower() for n in model_names), f"{label}: User model missing"
    assert any("AuditLogs" in n or "auditlogs" in n.lower() or "AuditLog" in n or "auditlog" in n.lower() for n in model_names), f"{label}: AuditLogs model missing"
    assert len(tasks) == 15, f"{label}: expected 15 tasks, got {len(tasks)}"
    assert len(nfrs) >= 8, f"{label}: expected >=8 NFR categories, got {len(nfrs)}"
    # Check no hospital-specific text leaked into non-hospital domains
    if domain != "hospital":
        arch_text = " ".join(plan["architecture_notes"]).lower()
        assert "clinical" not in arch_text, f"{label}: hospital text leaked into arch notes!"
        assert "prescription" not in arch_text, f"{label}: hospital text leaked into arch notes!"
        nfr_text = " ".join(c for n in nfrs for c in n["controls"]).lower()
        assert "appointment" not in nfr_text, f"{label}: hospital 'appointment' leaked into NFR controls!"
    print(f"  *** {label} PASSED ***")


# ── Ecommerce ────────────────────────────────────────────────────────────────
_test_domain(
    "ecommerce",
    [
        {"id": "s1", "title": "Product Catalog: Seller - manage", "persona": "Seller", "journey": "catalog_management", "ac": ["AC1", "AC2"]},
        {"id": "s2", "title": "Order Tracking: Buyer - view", "persona": "Buyer", "journey": "order_tracking", "ac": ["AC1", "AC2"]},
        {"id": "s3", "title": "Cart Checkout: Customer - manage", "persona": "Customer", "journey": "checkout", "ac": ["AC1", "AC2"]},
        {"id": "s4", "title": "Payment Processing: Customer - pay", "persona": "Customer", "journey": "payment", "ac": ["AC1"]},
        {"id": "s5", "title": "Review Writing: Customer - submit", "persona": "Customer", "journey": "reviews", "ac": ["AC1"]},
    ],
    "E-commerce",
)

# ── Education ────────────────────────────────────────────────────────────────
_test_domain(
    "education",
    [
        {"id": "s1", "title": "Course Registration: Student - enroll", "persona": "Student", "journey": "enrollment", "ac": ["AC1", "AC2"]},
        {"id": "s2", "title": "Assignment Submission: Student - submit", "persona": "Student", "journey": "assignments", "ac": ["AC1"]},
        {"id": "s3", "title": "Grade Management: Teacher - grade", "persona": "Teacher", "journey": "grading", "ac": ["AC1", "AC2"]},
        {"id": "s4", "title": "Attendance Tracking: Teacher - record", "persona": "Teacher", "journey": "attendance", "ac": ["AC1"]},
    ],
    "Education",
)

# ── HR ────────────────────────────────────────────────────────────────────────
_test_domain(
    "hr",
    [
        {"id": "s1", "title": "Leave Request: Employee - apply", "persona": "Employee", "journey": "leave", "ac": ["AC1", "AC2"]},
        {"id": "s2", "title": "Performance Review: Manager - conduct", "persona": "Manager", "journey": "performance", "ac": ["AC1"]},
        {"id": "s3", "title": "Payroll Processing: HR Admin - process", "persona": "HR Admin", "journey": "payroll", "ac": ["AC1", "AC2"]},
    ],
    "HR / Human Resources",
)

# ── Finance ──────────────────────────────────────────────────────────────────
_test_domain(
    "finance",
    [
        {"id": "s1", "title": "Account Opening: Customer - register", "persona": "Customer", "journey": "account_opening", "ac": ["AC1", "AC2"]},
        {"id": "s2", "title": "Transaction Processing: Teller - process", "persona": "Teller", "journey": "transactions", "ac": ["AC1"]},
        {"id": "s3", "title": "Loan Application: Customer - apply", "persona": "Customer", "journey": "lending", "ac": ["AC1"]},
    ],
    "Banking / Finance",
)

# ── Generic (unknown domain) ─────────────────────────────────────────────────
_test_domain(
    "pet grooming SaaS",
    [
        {"id": "s1", "title": "Booking Appointment: Pet Owner - book", "persona": "Pet Owner", "journey": "booking", "ac": ["AC1"]},
        {"id": "s2", "title": "Groomer Schedule: Groomer - manage", "persona": "Groomer", "journey": "scheduling", "ac": ["AC1"]},
    ],
    "Generic (pet grooming)",
)

print("\n\n*** ALL DOMAIN TESTS PASSED ***")
