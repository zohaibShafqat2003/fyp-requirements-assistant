from __future__ import annotations

from typing import Any, Callable, TypeVar


_F = TypeVar("_F", bound=Callable[..., Any])


def ai_function(*_args: Any, **_kwargs: Any):
    """Best-effort shim for Agent Framework's @ai_function.

    Phase B goal: keep our tool wrappers importable even when the external
    Agent Framework package isn't installed in a given environment.

    When Agent Framework is available, we delegate to its decorator.
    Otherwise, this is a no-op decorator.
    """

    try:
        # We intentionally keep this import very defensive because the exact
        # public import path can differ across pre-release builds.
        from agent_framework import ai_function as _af_ai_function  # type: ignore

        return _af_ai_function(*_args, **_kwargs)
    except Exception:  # pragma: no cover
        def _decorator(fn: _F) -> _F:
            return fn

        return _decorator
