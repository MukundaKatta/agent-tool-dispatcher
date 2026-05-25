"""Dispatch tool calls by name to registered Python handler functions."""

from __future__ import annotations

from .core import DispatchError, DispatchResult, ToolDispatcher

__all__ = [
    "DispatchError",
    "DispatchResult",
    "ToolDispatcher",
]
