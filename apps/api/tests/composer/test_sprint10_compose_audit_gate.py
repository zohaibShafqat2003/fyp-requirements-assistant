import pytest

from maf.tools.compose import (
    _enforce_artifact_format_audit,
    _is_strict_artifact_format_audit_enabled,
)


def test_strict_audit_gate_raises_when_audit_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAF_STRICT_ARTIFACT_FORMAT_AUDIT", "1")
    assert _is_strict_artifact_format_audit_enabled() is True

    with pytest.raises(RuntimeError, match="artifact format audit failed"):
        _enforce_artifact_format_audit(
            audit_result={"status": "fail", "missing": ["srs.pdf"]},
            strict_enabled=True,
        )


def test_non_strict_audit_gate_allows_fail_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAF_STRICT_ARTIFACT_FORMAT_AUDIT", "0")
    assert _is_strict_artifact_format_audit_enabled() is False

    _enforce_artifact_format_audit(
        audit_result={"status": "fail", "missing": ["srs.pdf"]},
        strict_enabled=False,
    )
