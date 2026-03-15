# -*- coding: utf-8 -*-
"""
L1 DDA Router — Domain detection and agent preparation endpoints.

Endpoints:
  POST /dda/detect  — Detect domain and journey from a brief
  POST /dda/prepare — Prepare full AgentKit (DomainPack + DDAs)
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from dda import (
    BriefInput,
    DomainPack,
    AgentKit,
    detect_domain,
    prepare_agentkit,
)
from dda.loaders import load_ontology

router = APIRouter()


def _success_response(data):
    """
    Simple success envelope for all DDA endpoints.
    """
    return {
        "ok": True,
        "data": data,
        "error": None,
    }


def _error_response(message: str, code: str = "INTERNAL_ERROR", status_code: int = 500):
    """
    Helper to raise HTTP errors with a consistent JSON envelope.
    """
    raise HTTPException(
        status_code=status_code,
        detail={
            "ok": False,
            "data": None,
            "error": {
                "code": code,
                "message": message,
            },
        },
    )


@router.post(
    "/detect",
    response_model=dict,
    summary="Detect domain and journey from a brief (L1)",
)
def dda_detect(brief: BriefInput):
    """
    Run rules-first domain + journey detection for a given brief.

    Returns a DomainPack wrapped in a simple { ok, data } envelope.
    """
    try:
        domain_pack: DomainPack = detect_domain(brief)
    except Exception as exc:  # noqa: BLE001
        _error_response(
            message=f"Domain detection failed: {exc}",
            code="DDA_DETECT_FAILED",
            status_code=500,
        )

    return _success_response(domain_pack.model_dump())


@router.post(
    "/prepare",
    response_model=dict,
    summary="Prepare full AgentKit (DomainPack + DDAs) from a brief (L1)",
)
def dda_prepare(brief: BriefInput):
    """
    Run the full L1 pipeline:

      1) Domain detection (DomainPack)
      2) Agent building (AgentKit)

    Returns an AgentKit wrapped in a { ok, data } envelope.
    """
    try:
        agent_kit: AgentKit = prepare_agentkit(brief)
    except Exception as exc:  # noqa: BLE001
        _error_response(
            message=f"AgentKit preparation failed: {exc}",
            code="DDA_PREPARE_FAILED",
            status_code=500,
        )

    return _success_response(agent_kit.model_dump())


@router.get(
    "/ontology",
    response_model=dict,
    summary="Get ontology for a given domain (L1)",
)
def get_ontology(domain: str):
    """
    Return the ontology for a given domain (v1 only for now).

    Example: /dda/ontology?domain=hospital
    """
    try:
        data = load_ontology(domain, version=1)
    except Exception as exc:  # noqa: BLE001
        _error_response(
            message=f"Ontology load failed: {exc}",
            code="DDA_ONTOLOGY_FAILED",
            status_code=400,
        )

    return _success_response(data)

