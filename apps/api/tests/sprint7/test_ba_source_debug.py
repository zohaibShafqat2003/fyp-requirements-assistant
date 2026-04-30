# -*- coding: utf-8 -*-
from maf.runner import (
    BA_SOURCE_LLM,
    BA_SOURCE_NATIVE_FALLBACK,
    BA_SOURCE_SHADOW_NATIVE,
    BA_FALLBACK_AF_SCHEMA_ERROR,
    _ba_mode_from_af_mode,
    _normalize_ba_source_decision,
)


def test_ba_source_llm_when_af_active_and_valid() -> None:
    mode = _ba_mode_from_af_mode("active")
    source, fallback = _normalize_ba_source_decision("af_llm", None)
    assert mode == "active"
    assert source == BA_SOURCE_LLM
    assert fallback is None


def test_ba_source_native_fallback_when_af_schema_invalid() -> None:
    source, fallback = _normalize_ba_source_decision(
        "af_fallback_to_native",
        "af_schema_invalid",
    )
    assert source == BA_SOURCE_NATIVE_FALLBACK
    assert fallback == BA_FALLBACK_AF_SCHEMA_ERROR


def test_ba_source_shadow_native_when_shadow_mode() -> None:
    mode = _ba_mode_from_af_mode("shadow")
    source, _fallback = _normalize_ba_source_decision("af_shadow_only", None)
    assert mode == "shadow"
    assert source == BA_SOURCE_SHADOW_NATIVE
