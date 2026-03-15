# -*- coding: utf-8 -*-
"""Quick smoke test for LeadDev v3 DET agent + completeness guard."""
from maf.agents.leaddev_agent import build_dev_plan
from validate.rules import check_dev_plan_completeness

plan = build_dev_plan(
    stories=[
        {"id": "story_001", "title": "Patient Intake: Doctor - manage", "persona": "Doctor", "journey": "patient_intake", "ac": ["AC1","AC2","AC3","AC4"]},
        {"id": "story_002", "title": "Lab Management: Lab Technician - review", "persona": "Lab Technician", "journey": "lab_management", "ac": ["AC1","AC2","AC3"]},
        {"id": "story_003", "title": "Billing: Billing Operator - manage", "persona": "Billing Operator", "journey": "billing", "ac": ["AC1","AC2","AC3"]},
        {"id": "story_004", "title": "Appointments: Clerk - manage", "persona": "Clerk", "journey": "appointments", "ac": ["AC1","AC2"]},
        {"id": "story_005", "title": "Medical Records: Doctor - review", "persona": "Doctor", "journey": "medical_records", "ac": ["AC1","AC2"]},
        {"id": "story_006", "title": "Pharmacy: Patient - review", "persona": "Patient", "journey": "pharmacy", "ac": ["AC1","AC2"]},
    ],
    uiux_pack={
        "screens": [
            {"name": "Dashboard", "journey": "patient_intake", "derived_from_story_ids": ["story_001"], "permissions_required": ["Doctor"], "ui_acceptance_criteria": ["AC1"]},
            {"name": "Lab Orders", "journey": "lab_management", "derived_from_story_ids": ["story_002"], "permissions_required": ["Lab Technician"], "ui_acceptance_criteria": ["AC1"]},
        ],
    },
    context_pack={"domain": "hospital"},
    domain_pack={"ontology_ref": "hospital-v1"},
)

eps = plan["api_endpoints"]
models = plan["data_models"]
tasks = plan["tasks"]
nfrs = plan["nfr_controls"]

methods = set(e["method"] for e in eps)
model_names = [m["name"] for m in models]
task_cats = [t["category"] for t in tasks]
nfr_cats = [n["category"] for n in nfrs]

print("=== ENDPOINTS ===")
print(f"  Total: {len(eps)}")
print(f"  Methods: {sorted(methods)}")
for e in eps[:4]:
    print(f"    {e['method']} {e['path']} -> authz={e['authz'][:2]}")
print("  ...")

print()
print("=== DATA MODELS ===")
print(f"  Total: {len(models)}")
print(f"  Names: {model_names}")
for m in models:
    field_names = [f["name"] for f in m["fields"]]
    has_deleted_at = "deleted_at" in field_names
    has_version = "version" in field_names
    encrypted = [f["name"] for f in m["fields"] if "ENCRYPTED_PHI" in (f.get("constraints") or [])]
    print(f"    {m['name']}: {len(m['fields'])} fields, {len(m['relations'])} rels, soft-del={has_deleted_at}, ver={has_version}, encrypted={encrypted}")

print()
print("=== TASKS ===")
print(f"  Total: {len(tasks)}")
for t in tasks:
    print(f"    [{t['category']}] {t['title'][:60]} deps={len(t['depends_on'])} stories={len(t['story_ids'])}")

print()
print("=== NFR CONTROLS ===")
print(f"  Total: {len(nfrs)}")
for n in nfrs:
    print(f"    {n['category']}: {len(n['controls'])} controls")

print()
print("=== ARCHITECTURE NOTES ===")
for n in plan["architecture_notes"]:
    print(f"    {n[:90]}")

print()
print("=== DEPLOYMENT NOTES ===")
print(f"  Total: {len(plan['deployment_notes'])}")
for d in plan["deployment_notes"]:
    print(f"    {d[:80]}")

print()
print("=== COMPLETENESS CHECK ===")
w = check_dev_plan_completeness(plan)
print(f"  Warnings: {len(w)}")
for x in w:
    print(f"    - {x}")

# ── Core structural assertions ───────────────────────────────────────────────
assert "PATCH" in methods, "PATCH missing!"
assert "DELETE" in methods, "DELETE missing!"
assert "User" in model_names or "user" in [n.lower() for n in model_names], "User model missing!"
assert "AuditLogs" in model_names or "auditlogs" in [n.lower() for n in model_names], "AuditLogs model missing!"
assert any("rbac" in c.lower() for c in task_cats), "RBAC task missing!"
assert any("encryption" in c.lower() for c in task_cats), "Encryption task missing!"
assert any("secrets" in c.lower() for c in task_cats), "Secrets task missing!"
assert any("compliance" in c.lower() for c in task_cats), "Compliance task missing!"
assert any("ratelimiting" in c.lower() for c in task_cats), "RateLimiting task missing!"
assert any("errormiddleware" in c.lower() for c in task_cats), "ErrorMiddleware task missing!"
assert any("pagination" in c.lower() for c in task_cats), "Pagination task missing!"
assert any("concurrency" in c.lower() for c in nfr_cats), "Concurrency NFR missing!"
assert any("data_protection" in c.lower() for c in nfr_cats), "data_protection NFR missing!"
assert any("secrets_management" in c.lower() for c in nfr_cats), "secrets_management NFR missing!"
assert any("compliance" in c.lower() for c in nfr_cats), "compliance NFR missing!"
assert len(w) == 0, f"Completeness warnings: {w}"

# ── Fix 1+2: Pharmacist + Compliance Officer formal personas ─────────────────
# Audit verify endpoint present with plural audit-logs path
audit_verify = [e for e in eps if "audit-logs" in e["path"].lower() and "verify" in e["path"].lower() and e["method"] == "GET"]
assert audit_verify, "Missing GET /audit-logs/verify endpoint!"
print(f"  Audit verify endpoint: {audit_verify[0]['path']}")

# Compliance Officer in audit-logs endpoint authz
audit_gets = [e for e in eps if "audit-logs" in e["path"].lower() and e["method"] == "GET"]
all_audit_authz = set()
for e in audit_gets:
    all_audit_authz.update(e.get("authz") or [])
assert "Compliance Officer" in all_audit_authz, f"Compliance Officer missing from audit-logs GET authz! Got: {all_audit_authz}"
print(f"  Compliance Officer in audit-logs authz: OK")

# Pharmacist in prescription GET authz (hospital domain)
rx_gets = [e for e in eps if "prescription" in e["path"].lower() and e["method"] == "GET"]
if rx_gets:
    rx_authz = set()
    for e in rx_gets:
        rx_authz.update(e.get("authz") or [])
    assert "Pharmacist" in rx_authz, f"Pharmacist missing from prescription GET authz! Got: {rx_authz}"
    print(f"  Pharmacist in prescription GET authz: OK")

# ── Fix 3: Story-to-Task coverage (infra tasks link all stories) ─────────────
for t in tasks:
    assert len(t["story_ids"]) > 0, f"Task [{t['category']}] has empty story_ids — traceability gap!"
print(f"  All 15 tasks have story_ids traceability: OK")

# ── Fix 4: access_reason on ALL PHI resources ────────────────────────────────
for resource_kw in ["patient", "billing", "appointment", "lab", "prescription"]:
    res_gets = [e for e in eps if resource_kw in e["path"].lower() and e["method"] == "GET"]
    for rg in res_gets:
        req = rg.get("request_schema") or {}
        assert "access_reason" in req, f"GET {rg['path']} missing access_reason!"
print(f"  access_reason on all PHI GETs: OK")

# ── Fix 5: Idempotency key on booking/invoice/lab POST ───────────────────────
for resource_kw in ["billing", "appointment", "lab"]:
    res_posts = [e for e in eps if resource_kw in e["path"].lower() and e["method"] == "POST"]
    for rp in res_posts:
        req = rp.get("request_schema") or {}
        assert "idempotency_key" in req, f"POST {rp['path']} missing idempotency_key!"
print(f"  Idempotency key on billing/appointment/lab POST: OK")

# ── Fix 6: Audit block signing strategy in arch notes ────────────────────────
arch_text = " ".join(plan["architecture_notes"]).lower()
assert "modular monolith" in arch_text, "'modular monolith' missing from architecture_notes!"
assert "audit event taxonomy" in arch_text or ".created" in arch_text, "Audit event taxonomy missing!"
assert "block signing" in arch_text or "rsa" in arch_text, "Audit block signing strategy missing from architecture_notes!"
assert "daily" in arch_text and "segment" in arch_text, "Daily segmentation missing from arch notes!"
print(f"  Architecture notes: modular monolith + taxonomy + block signing: OK")

# ── Fix 7: audit-logs naming consistency ─────────────────────────────────────
audit_paths = [e["path"] for e in eps if "audit" in e["path"].lower()]
for p in audit_paths:
    assert "audit-logs" in p, f"Audit path uses wrong naming: {p} (should be audit-logs)"
print(f"  Audit naming consistency (/audit-logs): OK ({len(audit_paths)} endpoints)")

print("\n*** ALL ASSERTIONS PASSED ***")
