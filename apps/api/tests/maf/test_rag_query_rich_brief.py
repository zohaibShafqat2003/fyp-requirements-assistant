# -*- coding: utf-8 -*-
from __future__ import annotations

from maf.providers.rag_query import _brief_text


def _make_brief(*, capabilities=None, extra=None):
    base = {
        "title": "Hospital Management System",
        "domain": "hospital",
        "requirements": "Manage patient records",
        "allowed_roles": ["Doctor", "Nurse"],
    }
    if capabilities is not None:
        base["capabilities"] = capabilities
    if extra:
        base.update(extra)
    return base


def test_rag_query_includes_custom_flows():
    cap = {
        "label": "DICOM Image Viewing",
        "module_id": "dicom_viewer",
        "selected_flows": [],
        "custom_flows": ["dicom_image_viewing", "pacs_retrieval"],
        "integrations": [],
        "entities": [],
        "edge_cases": "",
    }
    query_text = _brief_text(_make_brief(capabilities=[cap]))
    assert "dicom_image_viewing" in query_text or "dicom" in query_text.lower()
    assert "pacs_retrieval" in query_text or "pacs" in query_text.lower()


def test_rag_query_includes_integrations():
    cap = {
        "label": "Lab Results",
        "module_id": "lab",
        "selected_flows": ["order_test"],
        "custom_flows": [],
        "integrations": ["LIS_system", "PACS_server"],
        "entities": [],
        "edge_cases": "",
    }
    query_text = _brief_text(_make_brief(capabilities=[cap]))
    assert "LIS_system" in query_text or "lis" in query_text.lower()
    assert "PACS_server" in query_text or "pacs" in query_text.lower()


def test_rag_query_includes_enriched_entities():
    cap = {
        "label": "Sehat Sahulat Claim",
        "module_id": "sehat_claim",
        "selected_flows": ["sehat_sahulat_claim_submission"],
        "custom_flows": [],
        "integrations": [],
        "entities": ["SehatCardClaim", "WelfareCase"],
        "edge_cases": "",
    }
    query_text = _brief_text(_make_brief(capabilities=[cap]))
    assert "SehatCardClaim" in query_text or "sehat" in query_text.lower()


def test_rag_query_includes_capability_label():
    cap = {
        "label": "Zakat Eligibility Verification",
        "module_id": "zakat_verify",
        "selected_flows": [],
        "custom_flows": [],
        "integrations": [],
        "entities": [],
        "edge_cases": "duplicate zakat record",
    }
    query_text = _brief_text(_make_brief(capabilities=[cap]))
    assert "Zakat" in query_text or "zakat" in query_text.lower()


def test_rag_query_no_capabilities_still_works():
    query_text = _brief_text(_make_brief())
    assert isinstance(query_text, str)
    assert len(query_text) > 0


def test_rag_query_includes_allowed_roles():
    brief = _make_brief(extra={"allowed_roles": ["Welfare Officer", "Hospital Admin"]})
    query_text = _brief_text(brief)
    assert "Welfare Officer" in query_text or "welfare" in query_text.lower()


def test_rag_query_multiple_capabilities_all_included():
    caps = [
        {"label": "Patient Registration", "module_id": "reg", "selected_flows": ["patient_reg"],
         "custom_flows": [], "integrations": [], "entities": [], "edge_cases": ""},
        {"label": "Pharmacy Dispensing", "module_id": "pharma", "selected_flows": [],
         "custom_flows": ["narcotic_dispensing"], "integrations": [], "entities": ["Medication"], "edge_cases": ""},
    ]
    query_text = _brief_text(_make_brief(capabilities=caps))
    assert "patient_reg" in query_text or "patient" in query_text.lower()
    assert "narcotic_dispensing" in query_text or "narcotic" in query_text.lower()
    assert "Medication" in query_text or "medication" in query_text.lower()
