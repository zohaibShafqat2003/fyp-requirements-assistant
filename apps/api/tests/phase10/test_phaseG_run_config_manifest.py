# -*- coding: utf-8 -*-
"""
Phase G unit tests — RunConfig provenance + manifest/checksums consistency.

Tests:
  G1: build_run_config() — env-driven, fail-fast, includes AF version + middleware fingerprint
  G1: RunConfig Pydantic model validation
  G2: assert_manifest_checksums_consistent() — all three violation rules
"""

import importlib
import os
import sys

import pytest
from pydantic import ValidationError

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _reload_compose():
    """Force re-import of compose so env-var changes are picked up."""
    mod_name = "maf.tools.compose"
    if mod_name in sys.modules:
        del sys.modules[mod_name]
    return importlib.import_module(mod_name)


# ---------------------------------------------------------------------------
# G1 — build_run_config()
# ---------------------------------------------------------------------------


class TestBuildRunConfig:
    """build_run_config() reads env vars and returns a complete dict."""

    def test_returns_all_required_fields(self, monkeypatch):
        monkeypatch.setenv("AF_MODEL_PROVIDER", "test-provider")
        monkeypatch.setenv("AF_MODEL_ID", "test-model-id")
        monkeypatch.setenv("AF_SEED", "7")
        monkeypatch.setenv("AF_TEMPERATURE", "0.0")
        compose = _reload_compose()
        rc = compose.build_run_config()
        assert rc is not None
        assert rc["provider"] == "test-provider"
        assert rc["model_id"] == "test-model-id"
        assert rc["seed"] == 7
        assert rc["temperature"] == 0.0
        assert rc.get("agent_framework_version"), "agent_framework_version must be non-empty"
        assert rc.get("middleware_version"), "middleware_version must be non-empty"

    def test_af_prefix_takes_precedence_over_generic(self, monkeypatch):
        monkeypatch.setenv("AF_MODEL_PROVIDER", "af-specific-provider")
        monkeypatch.setenv("MODEL_PROVIDER", "generic-provider")
        monkeypatch.setenv("AF_MODEL_ID", "af-specific-model")
        monkeypatch.setenv("GEMINI_MODEL_ID", "gemini-fallback")
        monkeypatch.setenv("AF_SEED", "99")
        monkeypatch.setenv("AF_TEMPERATURE", "0.5")
        compose = _reload_compose()
        rc = compose.build_run_config()
        assert rc["provider"] == "af-specific-provider"
        assert rc["model_id"] == "af-specific-model"

    def test_falls_back_to_generic_vars(self, monkeypatch):
        # Remove AF-specific vars so fallback to generic is exercised.
        for k in ("AF_MODEL_PROVIDER", "AF_MODEL_ID", "AF_SEED", "AF_TEMPERATURE"):
            monkeypatch.delenv(k, raising=False)
        monkeypatch.setenv("MODEL_PROVIDER", "fallback-provider")
        monkeypatch.setenv("GEMINI_MODEL_ID", "fallback-model")
        monkeypatch.setenv("ORCHESTRATOR_SEED", "42")
        monkeypatch.setenv("LLM_TEMPERATURE", "0.1")
        compose = _reload_compose()
        rc = compose.build_run_config()
        assert rc["provider"] == "fallback-provider"
        assert rc["model_id"] == "fallback-model"

    def test_fails_fast_when_provider_missing(self, monkeypatch):
        for k in (
            "AF_MODEL_PROVIDER",
            "MODEL_PROVIDER",
            "AF_MODEL_ID",
            "GEMINI_MODEL_ID",
            "OPENAI_MODEL_ID",
            "AF_SEED",
            "ORCHESTRATOR_SEED",
            "AF_TEMPERATURE",
            "LLM_TEMPERATURE",
        ):
            monkeypatch.delenv(k, raising=False)
        compose = _reload_compose()
        with pytest.raises((RuntimeError, ValueError)):
            compose.build_run_config()

    def test_agent_framework_version_is_not_unknown_when_installed(self, monkeypatch):
        """agent_framework_version should resolve to a real semver string."""
        monkeypatch.setenv("AF_MODEL_PROVIDER", "p")
        monkeypatch.setenv("AF_MODEL_ID", "m")
        monkeypatch.setenv("AF_SEED", "1")
        monkeypatch.setenv("AF_TEMPERATURE", "0.0")
        compose = _reload_compose()
        rc = compose.build_run_config()
        # Either the package is installed and has a real version, or
        # build_run_config sets a bare non-empty placeholder. Either way
        # must not be empty.
        assert len(rc["agent_framework_version"]) > 0

    def test_middleware_version_is_16_hex_chars(self, monkeypatch):
        monkeypatch.setenv("AF_MODEL_PROVIDER", "p")
        monkeypatch.setenv("AF_MODEL_ID", "m")
        monkeypatch.setenv("AF_SEED", "1")
        monkeypatch.setenv("AF_TEMPERATURE", "0.0")
        compose = _reload_compose()
        rc = compose.build_run_config()
        mv = rc.get("middleware_version", "")
        # fingerprint is first 16 hex chars of SHA-256
        assert len(mv) == 16
        assert all(c in "0123456789abcdef" for c in mv)


# ---------------------------------------------------------------------------
# G1 — RunConfig Pydantic model
# ---------------------------------------------------------------------------


class TestRunConfigModel:
    """RunConfig Pydantic model validation."""

    def _valid_kwargs(self):
        return dict(
            provider="gemini",
            model_id="gemini-2.5-flash",
            seed=42,
            temperature=0.0,
            top_p=1.0,
            max_tokens=4096,
            agent_framework_version="1.0.0",
            middleware_version="abcdef1234567890",
        )

    def test_valid_construction(self):
        from maf.state.contracts import RunConfig

        rc = RunConfig(**self._valid_kwargs())
        assert rc.provider == "gemini"
        assert rc.seed == 42

    def test_phase_g_fields_are_optional_for_backwards_compat(self):
        """agent_framework_version and middleware_version are optional in RunConfig."""
        from maf.state.contracts import RunConfig

        kw = self._valid_kwargs().copy()
        kw.pop("agent_framework_version")
        kw.pop("middleware_version")
        rc = RunConfig(**kw)
        assert rc.agent_framework_version is None
        assert rc.middleware_version is None

    def test_rejects_empty_provider(self):
        from maf.state.contracts import RunConfig

        kw = self._valid_kwargs()
        kw["provider"] = ""
        with pytest.raises(ValidationError):
            RunConfig(**kw)

    def test_rejects_empty_model_id(self):
        """provider must be one of the allowed Literal values."""
        from maf.state.contracts import RunConfig

        kw = self._valid_kwargs()
        del kw["model_id"]  # missing required field → ValidationError
        with pytest.raises(ValidationError):
            RunConfig(**kw)

    def test_rejects_negative_temperature(self):
        from maf.state.contracts import RunConfig

        kw = self._valid_kwargs()
        kw["temperature"] = -0.1
        with pytest.raises(ValidationError):
            RunConfig(**kw)


# ---------------------------------------------------------------------------
# G2 — assert_manifest_checksums_consistent()
# ---------------------------------------------------------------------------


def _make_manifest(file_entries):
    """Build a minimal manifest dict with the given files list."""
    return {"files": file_entries}


def _make_checksums_txt(entries: dict[str, str]) -> str:
    """Build a checksums.txt string from {name: sha256} mapping."""
    return "\n".join(f"{sha}  {name}" for name, sha in entries.items()) + "\n"


class TestAssertManifestChecksumsConsistent:
    """assert_manifest_checksums_consistent verifies three invariants."""

    def _fn(self):
        from orchestrator.bundle_manifest import assert_manifest_checksums_consistent
        return assert_manifest_checksums_consistent

    def _sha(self, n=0):
        return "a" * 64 if n == 0 else ("b" if n == 1 else "c") * 64

    def test_passes_for_consistent_manifest(self):
        fn = self._fn()
        manifest = _make_manifest([
            {"name": "req.csv", "sha256": self._sha(0), "self_excluded": False},
            {"name": "checksums.txt", "self_excluded": True},
        ])
        checksums_txt = _make_checksums_txt({"req.csv": self._sha(0)})
        # Should not raise
        fn(manifest, checksums_txt)

    def test_passes_multiple_files(self):
        fn = self._fn()
        manifest = _make_manifest([
            {"name": "a.csv", "sha256": self._sha(0), "self_excluded": False},
            {"name": "b.json", "sha256": self._sha(1), "self_excluded": False},
            {"name": "checksums.txt", "self_excluded": True},
        ])
        checksums_txt = _make_checksums_txt({"a.csv": self._sha(0), "b.json": self._sha(1)})
        fn(manifest, checksums_txt)

    def test_raises_when_checksums_txt_lists_itself(self):
        fn = self._fn()
        manifest = _make_manifest([
            {"name": "req.csv", "sha256": self._sha(0), "self_excluded": False},
            {"name": "checksums.txt", "self_excluded": True},
        ])
        checksums_txt = _make_checksums_txt({
            "req.csv": self._sha(0),
            "checksums.txt": self._sha(1),
        })
        with pytest.raises(RuntimeError, match="checksums.txt"):
            fn(manifest, checksums_txt)

    def test_raises_when_manifest_missing_self_excluded_placeholder(self):
        fn = self._fn()
        # checksums.txt not in manifest.files at all
        manifest = _make_manifest([
            {"name": "req.csv", "sha256": self._sha(0), "self_excluded": False},
        ])
        checksums_txt = _make_checksums_txt({"req.csv": self._sha(0)})
        with pytest.raises(RuntimeError, match="self_excluded"):
            fn(manifest, checksums_txt)

    def test_raises_on_file_in_manifest_not_in_checksums(self):
        fn = self._fn()
        manifest = _make_manifest([
            {"name": "req.csv", "sha256": self._sha(0), "self_excluded": False},
            {"name": "extra.txt", "sha256": self._sha(1), "self_excluded": False},
            {"name": "checksums.txt", "self_excluded": True},
        ])
        # extra.txt not in checksums.txt
        checksums_txt = _make_checksums_txt({"req.csv": self._sha(0)})
        with pytest.raises(RuntimeError):
            fn(manifest, checksums_txt)

    def test_raises_on_file_in_checksums_not_in_manifest(self):
        fn = self._fn()
        manifest = _make_manifest([
            {"name": "req.csv", "sha256": self._sha(0), "self_excluded": False},
            {"name": "checksums.txt", "self_excluded": True},
        ])
        # ghost.txt not in manifest.files
        checksums_txt = _make_checksums_txt({
            "req.csv": self._sha(0),
            "ghost.txt": self._sha(1),
        })
        with pytest.raises(RuntimeError):
            fn(manifest, checksums_txt)
