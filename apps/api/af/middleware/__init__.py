# -*- coding: utf-8 -*-
"""AF middleware package (Phase E).

Quality gate is the first real middleware - runs post-call for every AF agent.
"""

from .quality_gate import run_post_call_hooks

__all__ = ["run_post_call_hooks"]
