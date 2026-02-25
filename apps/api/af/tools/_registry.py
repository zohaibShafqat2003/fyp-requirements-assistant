from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from af.tools.policies import assert_tool_allowed


AfToolCallable = Callable[..., Awaitable[Any]]


@dataclass(frozen=True)
class AfToolRegistry:
    tools: dict[str, AfToolCallable]


_registry = AfToolRegistry(tools={})


def register_tool(*, name: str, fn: AfToolCallable) -> None:
    assert_tool_allowed(name)
    _registry.tools[name] = fn


def get_tool(name: str) -> AfToolCallable:
    fn = _registry.tools.get(name)
    if fn is None:
        raise KeyError(f"AF tool not registered: {name}")
    return fn


def list_tools() -> list[str]:
    return sorted(_registry.tools.keys())
