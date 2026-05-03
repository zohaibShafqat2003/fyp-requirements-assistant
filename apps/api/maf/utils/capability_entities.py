from __future__ import annotations

from typing import Any


def _add_unique(out: list[str], *items: str) -> None:
    for item in items:
        clean = str(item or "").strip()
        if clean and clean not in out:
            out.append(clean)


def infer_entities_for_custom_capability(cap: dict[str, Any], domain: str) -> list[str]:
    """Infer entity names for a capability by matching its text against domain keyword maps.

    Only called when the capability has no user-supplied entities.
    """
    text = " ".join([
        str(cap.get("label") or ""),
        " ".join(map(str, cap.get("custom_flows") or [])),
        " ".join(map(str, cap.get("selected_flows") or [])),
        str(cap.get("edge_cases") or ""),
        " ".join(map(str, cap.get("integrations") or [])),
    ]).lower()

    entities: list[str] = []

    if domain == "hospital":
        if any(k in text for k in ("zakat", "sehat", "claim", "welfare")):
            _add_unique(entities, "SehatCardClaim", "ZakatEligibility", "WelfareCase", "Invoice", "Payment")

        if any(k in text for k in ("dicom", "radiology", "pacs", "ris")):
            _add_unique(entities, "DICOMStudy", "RadiologyImage", "RadiologyReport", "LabResult")

        if "critical" in text and "alert" in text:
            _add_unique(entities, "CriticalAlert", "LabResult", "EscalationEvent")

        if any(k in text for k in ("narcotic", "dispensing", "controlled", "drug")):
            _add_unique(entities, "Medication", "Prescription", "ControlledDrugDispense", "AllergyProfile")

        if any(k in text for k in ("sterile", "supply", "stock", "reorder", "inventory")):
            _add_unique(entities, "SterileSupply", "InventoryItem", "StockMovement")

        if any(k in text for k in ("unauthorized", "privacy", "hipaa", "compliance", "audit")):
            _add_unique(entities, "AccessEvent", "AuditLog", "PrivacyIncident", "ComplianceReport")

        if "discharge" in text:
            _add_unique(entities, "DischargeSummary", "Encounter", "Patient")

        if "consent" in text:
            _add_unique(entities, "ConsentRecord", "Patient", "AuditLog")

        if any(k in text for k in ("appointment", "reminder", "rescheduling", "schedule")):
            _add_unique(entities, "Appointment", "ProviderSchedule", "Notification", "Patient")

        if any(k in text for k in ("surgical", "operation theatre", "ot occupancy", "theatre")):
            _add_unique(entities, "OperationTheatre", "SurgicalCase", "Encounter")

        if any(k in text for k in ("roster", "attendance", "payroll", "shift")):
            _add_unique(entities, "StaffRoster", "AttendanceRecord", "Payroll")

        if any(k in text for k in ("lis", "lab", "specimen", "pathology")):
            _add_unique(entities, "LabResult", "Specimen", "LabOrder")

        if any(k in text for k in ("vital", "monitoring", "observation")):
            _add_unique(entities, "VitalSign", "Observation", "Patient")

    elif domain == "finance":
        if "loan" in text:
            _add_unique(entities, "LoanApplication", "Borrower", "CreditDecision")
        if any(k in text for k in ("kyc", "aml")):
            _add_unique(entities, "KycProfile", "AmlAlert", "ComplianceCase")
        if "transaction" in text:
            _add_unique(entities, "Transaction", "LedgerEntry", "Account")
        if "fraud" in text:
            _add_unique(entities, "FraudCase", "Transaction", "Alert")
        if any(k in text for k in ("investment", "portfolio")):
            _add_unique(entities, "Portfolio", "Asset", "TradeOrder")

    elif domain == "ecommerce":
        if any(k in text for k in ("checkout", "payment", "cart")):
            _add_unique(entities, "Cart", "Order", "Payment")
        if any(k in text for k in ("inventory", "stock", "warehouse")):
            _add_unique(entities, "Product", "InventoryItem", "StockMovement")
        if any(k in text for k in ("refund", "return")):
            _add_unique(entities, "ReturnRequest", "Refund", "Order")
        if any(k in text for k in ("seller", "vendor")):
            _add_unique(entities, "Seller", "Product", "StoreFront")
        if "delivery" in text:
            _add_unique(entities, "Shipment", "DeliveryEvent", "Order")

    elif domain == "school":
        if "admission" in text:
            _add_unique(entities, "AdmissionApplication", "Student", "Guardian")
        if "fee" in text:
            _add_unique(entities, "FeeInvoice", "Payment", "Student")
        if "exam" in text:
            _add_unique(entities, "Exam", "Grade", "Student")
        if any(k in text for k in ("attendance", "timetable")):
            _add_unique(entities, "AttendanceRecord", "Timetable", "Student")

    return entities


def enrich_capability_entities(
    capabilities: list[dict[str, Any]],
    domain: str,
) -> list[dict[str, Any]]:
    """Fill in missing entities for capabilities using domain keyword inference.

    Skips any capability that already has a non-empty entities list.
    Returns a new list; original dicts are not mutated.
    """
    out: list[dict[str, Any]] = []
    for cap in capabilities or []:
        c = dict(cap)
        if not list(c.get("entities") or []):
            inferred = infer_entities_for_custom_capability(c, domain)
            if inferred:
                c["entities"] = inferred
        out.append(c)
    return out
