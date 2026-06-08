"""Dispatch tool calls by name to registered Python handler functions.

Example::

    from agent_tool_dispatcher import ToolDispatcher

    dispatcher = ToolDispatcher()

    @dispatcher.register("search")
    def search(query: str, limit: int = 10) -> str:
        return f"results for {query!r}"

    @dispatcher.register("add")
    def add(a: int, b: int) -> int:
        return a + b

    result = dispatcher.dispatch("search", {"query": "hello"})
    print(result.ok)      # True
    print(result.value)   # "results for 'hello'"

    result = dispatcher.dispatch("unknown_tool", {})
    print(result.ok)      # False
    print(result.error)   # "Tool not registered: 'unknown_tool'"
"""

from __future__ import annotations

import traceback
from dataclasses import dataclass, field
from typing import Any, Callable


class DispatchError(Exception):
    """Raised for misconfiguration of the dispatcher (not handler exceptions)."""


@dataclass
class DispatchResult:
    """Result of a single tool dispatch.

    Attributes:
        tool_name:  Name of the tool that was dispatched.
        ok:         ``True`` if the handler returned normally.
        value:      Return value from the handler. ``None`` when ``ok`` is
            ``False`` (the value field is never populated on failure).
        error:      Error message string (if not ok), e.g.
            ``"ValueError: bad input"``.
        exception:  Original exception instance (if not ok and one was raised).
        traceback:  Formatted traceback string (if a handler raised and the
            exception was caught). Empty string otherwise.
    """

    tool_name: str
    ok: bool
    value: Any = None
    error: str = ""
    exception: BaseException | None = field(default=None, repr=False)
    traceback: str = field(default="", repr=False)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation.

        The ``exception`` field is omitted because exception instances are not
        guaranteed to be JSON serialisable; use :attr:`error` and
        :attr:`traceback` for diagnostics instead.
        """
        return {
            "tool_name": self.tool_name,
            "ok": self.ok,
            "value": self.value,
            "error": self.error,
            "traceback": self.traceback,
        }

    def __repr__(self) -> str:
        if self.ok:
            return f"DispatchResult(tool={self.tool_name!r}, ok=True)"
        return (
            f"DispatchResult(tool={self.tool_name!r}, "
            f"ok=False, error={self.error!r})"
        )


Handler = Callable[..., Any]

_SENTINEL = object()  # marks "not provided"


class ToolDispatcher:
    """Register Python callables as tool handlers and dispatch calls by name.

    Example::

        dispatcher = ToolDispatcher()

        @dispatcher.register("greet")
        def greet(name: str) -> str:
            return f"Hello, {name}!"

        result = dispatcher.dispatch("greet", {"name": "Alice"})
        assert result.ok
        assert result.value == "Hello, Alice!"
    """

    def __init__(self, *, catch_errors: bool = True) -> None:
        """
        Args:
            catch_errors: If ``True`` (default), exceptions from handlers are
                caught and returned as failed :class:`DispatchResult` objects.
                If ``False``, exceptions propagate to the caller.
        """
        self._handlers: dict[str, Handler] = {}
        self._catch_errors = catch_errors

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register(
        self,
        name: str,
        fn: Handler | None = None,
    ) -> Any:
        """Register a handler function, or use as a decorator.

        Can be used two ways::

            # Direct registration
            dispatcher.register("search", search_fn)

            # Decorator
            @dispatcher.register("search")
            def search_fn(query: str) -> str:
                ...

        Args:
            name: Tool name to register under.
            fn:   Handler callable, or ``None`` when used as a decorator.

        Returns:
            The handler function (so the decorator form works transparently).

        Raises:
            DispatchError: If *name* is already registered or is empty.
        """
        if not name:
            raise DispatchError("Tool name must not be empty")
        if name in self._handlers:
            raise DispatchError(f"Tool already registered: {name!r}")

        if fn is not None:
            # Direct call: register(name, fn)
            if not callable(fn):
                raise DispatchError(f"Handler for {name!r} is not callable")
            self._handlers[name] = fn
            return fn

        # Decorator form: @register("name")
        def decorator(func: Handler) -> Handler:
            if not callable(func):
                raise DispatchError(f"Handler for {name!r} is not callable")
            if name in self._handlers:
                raise DispatchError(f"Tool already registered: {name!r}")
            self._handlers[name] = func
            return func

        return decorator

    def register_or_replace(self, name: str, fn: Handler) -> Handler:
        """Register a handler, replacing any existing one with the same name.

        Raises:
            DispatchError: If *name* is empty or *fn* is not callable.
        """
        if not name:
            raise DispatchError("Tool name must not be empty")
        if not callable(fn):
            raise DispatchError(f"Handler for {name!r} is not callable")
        self._handlers[name] = fn
        return fn

    def unregister(self, name: str) -> None:
        """Remove a registered handler.

        Raises:
            KeyError: If *name* is not registered.
        """
        if name not in self._handlers:
            raise KeyError(f"Tool not registered: {name!r}")
        del self._handlers[name]

    # ------------------------------------------------------------------
    # Query
    # ------------------------------------------------------------------

    def has(self, name: str) -> bool:
        """``True`` if a handler is registered for *name*."""
        return name in self._handlers

    def names(self) -> list[str]:
        """Sorted list of registered tool names."""
        return sorted(self._handlers)

    def count(self) -> int:
        """Number of registered handlers."""
        return len(self._handlers)

    def handler(self, name: str) -> Handler:
        """Return the raw handler callable.

        Raises:
            KeyError: If *name* is not registered.
        """
        fn = self._handlers.get(name)
        if fn is None:
            raise KeyError(f"Tool not registered: {name!r}")
        return fn

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------

    def dispatch(
        self,
        name: str,
        args: dict[str, Any] | None = None,
    ) -> DispatchResult:
        """Dispatch a tool call to its registered handler.

        Args:
            name: Tool name.
            args: Keyword arguments to pass to the handler.

        Returns:
            :class:`DispatchResult` with ``ok=True`` and the return value,
            or ``ok=False`` with an error message.
        """
        if args is None:
            args = {}

        fn = self._handlers.get(name)
        if fn is None:
            return DispatchResult(
                tool_name=name,
                ok=False,
                error=f"Tool not registered: {name!r}",
            )

        if self._catch_errors:
            try:
                value = fn(**args)
                return DispatchResult(tool_name=name, ok=True, value=value)
            except Exception as exc:
                tb = traceback.format_exc()
                return DispatchResult(
                    tool_name=name,
                    ok=False,
                    error=f"{type(exc).__name__}: {exc}",
                    exception=exc,
                    traceback=tb,
                )
        else:
            value = fn(**args)
            return DispatchResult(tool_name=name, ok=True, value=value)

    def dispatch_many(
        self,
        calls: list[dict[str, Any]],
    ) -> list[DispatchResult]:
        """Dispatch multiple tool calls in sequence.

        Each entry in *calls* must be a dict with a ``"name"`` key and an
        optional ``"args"`` key::

            results = dispatcher.dispatch_many([
                {"name": "search", "args": {"query": "hello"}},
                {"name": "add", "args": {"a": 1, "b": 2}},
            ])

        Args:
            calls: List of ``{"name": ..., "args": {...}}`` dicts.

        Returns:
            List of :class:`DispatchResult` objects in the same order.
        """
        results: list[DispatchResult] = []
        for call in calls:
            tool_name = call.get("name", "")
            tool_args = call.get("args") or {}
            results.append(self.dispatch(tool_name, tool_args))
        return results

    def clear(self) -> None:
        """Remove all registered handlers."""
        self._handlers.clear()

    # ------------------------------------------------------------------
    # Dunder
    # ------------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._handlers)

    def __repr__(self) -> str:
        return (
            f"ToolDispatcher(tools={self.count()}, "
            f"catch_errors={self._catch_errors})"
        )
