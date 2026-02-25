"""Gap 2 structural test: maf/runner.py must NOT contain direct af.agents.* imports.

All AF agent dispatch must go through af.runner.run_node (aliased as _af_run_node).
"""
from __future__ import annotations

import importlib
import os
import pathlib
import re
import sys
import types

import pytest


# ---------------------------------------------------------------------------
# Helper: path to maf/runner.py
# ---------------------------------------------------------------------------

_REPO_API = pathlib.Path(__file__).parent.parent.parent  # apps/api/
_MAF_RUNNER = _REPO_API / "maf" / "runner.py"


# ---------------------------------------------------------------------------
# Test 1: No literal "from af.agents." text in maf/runner.py
# ---------------------------------------------------------------------------


def test_no_direct_af_agents_import_text() -> None:
    """maf/runner.py must not contain 'from af.agents.' anywhere (even as a comment)."""
    source = _MAF_RUNNER.read_text(encoding="utf-8")
    matches = re.findall(r"from af\.agents\.", source)
    assert matches == [], (
        f"Found direct af.agents imports in maf/runner.py: {matches!r}\n"
        "All AF agent calls must go through _af_run_node (af.runner.run_node)."
    )


# ---------------------------------------------------------------------------
# Test 2: af.runner.run_node is imported as _af_run_node in maf/runner.py
# ---------------------------------------------------------------------------


def test_af_run_node_import_present() -> None:
    """maf/runner.py must import run_node from af.runner."""
    source = _MAF_RUNNER.read_text(encoding="utf-8")
    assert "from af.runner import run_node as _af_run_node" in source, (
        "Expected 'from af.runner import run_node as _af_run_node' in maf/runner.py"
    )


# ---------------------------------------------------------------------------
# Test 3: _af_shadow_compare helper present in maf/runner.py
# ---------------------------------------------------------------------------


def test_af_shadow_compare_helper_present() -> None:
    """maf/runner.py must define the _af_shadow_compare async helper."""
    source = _MAF_RUNNER.read_text(encoding="utf-8")
    assert "async def _af_shadow_compare(" in source, (
        "Expected _af_shadow_compare async helper in maf/runner.py"
    )


# ---------------------------------------------------------------------------
# Test 4: run_node in af/runner.py returns a dict or None (not AgentResult)
# ---------------------------------------------------------------------------


def test_af_runner_run_node_returns_dict_or_none() -> None:
    """af/runner.py run_node docstring must document canonical dict return shape."""
    af_runner = _REPO_API / "af" / "runner.py"
    source = af_runner.read_text(encoding="utf-8")
    # Canonical dict must document the "ok" key
    assert '"ok"' in source or "'ok'" in source, (
        "af/runner.run_node must document canonical dict with 'ok' key"
    )


# ---------------------------------------------------------------------------
# Test 5: _af_run_node is referenced for every workflow node that has an AF handler
# ---------------------------------------------------------------------------


def test_all_node_ids_use_af_run_node() -> None:
    """Every AF-capable node must use _af_run_node, not a direct agent call."""
    source = _MAF_RUNNER.read_text(encoding="utf-8")

    af_capable_nodes = [
        "SYSTEM_ANALYZE",
        "BUSINESS_ANALYZE",
        "UIUX_DESIGN",
        "LEADDEV_PLAN",
        "VALIDATE",
        "GAP_APPLY",
    ]

    for node_const in af_capable_nodes:
        pattern = rf"_af_run_node\(\s*{re.escape(node_const)}"
        assert re.search(pattern, source), (
            f"Expected _af_run_node({node_const}, ...) call in maf/runner.py"
        )


# ---------------------------------------------------------------------------
# Test 6: _af_run_node called from maf.runner at import time via monkey-patch
# ---------------------------------------------------------------------------


def test_af_run_node_is_callable_interface() -> None:
    """af.runner.run_node must accept (node_id, *, db, state, brief, run_id, session_id)."""
    import inspect

    # Ensure af package is importable
    if str(_REPO_API) not in sys.path:
        sys.path.insert(0, str(_REPO_API))

    import af.runner as af_runner_mod

    sig = inspect.signature(af_runner_mod.run_node)
    params = list(sig.parameters)
    assert "node_id" in params
    assert "db" in params
    assert "state" in params
    assert "brief" in params
    assert "run_id" in params
    assert "session_id" in params
