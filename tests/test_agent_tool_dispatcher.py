"""Tests for agent_tool_dispatcher."""

from __future__ import annotations

import pytest

from agent_tool_dispatcher import DispatchError, DispatchResult, ToolDispatcher

# ---------------------------------------------------------------------------
# DispatchResult
# ---------------------------------------------------------------------------


def test_dispatch_result_ok():
    r = DispatchResult(tool_name="search", ok=True, value="result")
    assert r.ok is True
    assert r.value == "result"
    assert r.error == ""
    assert r.exception is None


def test_dispatch_result_failed():
    r = DispatchResult(tool_name="search", ok=False, error="oops")
    assert r.ok is False
    assert r.error == "oops"


def test_dispatch_result_to_dict_ok():
    r = DispatchResult(tool_name="add", ok=True, value=42)
    d = r.to_dict()
    assert d["tool_name"] == "add"
    assert d["ok"] is True
    assert d["value"] == 42
    assert d["error"] == ""


def test_dispatch_result_to_dict_failed():
    r = DispatchResult(tool_name="x", ok=False, error="bad")
    d = r.to_dict()
    assert d["ok"] is False
    assert d["error"] == "bad"


def test_dispatch_result_repr_ok():
    r = DispatchResult(tool_name="search", ok=True)
    assert "ok=True" in repr(r)
    assert "search" in repr(r)


def test_dispatch_result_repr_failed():
    r = DispatchResult(tool_name="x", ok=False, error="msg")
    assert "ok=False" in repr(r)
    assert "msg" in repr(r)


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------


def test_register_direct():
    d = ToolDispatcher()
    d.register("greet", lambda name: f"Hello, {name}!")
    assert d.has("greet")


def test_register_decorator():
    d = ToolDispatcher()

    @d.register("add")
    def add(a: int, b: int) -> int:
        return a + b

    assert d.has("add")
    assert add(1, 2) == 3  # decorator returns the fn unchanged


def test_register_duplicate_raises():
    d = ToolDispatcher()
    d.register("x", lambda: None)
    with pytest.raises(DispatchError):
        d.register("x", lambda: None)


def test_register_empty_name_raises():
    d = ToolDispatcher()
    with pytest.raises(DispatchError):
        d.register("", lambda: None)


def test_register_or_replace():
    d = ToolDispatcher()
    d.register("x", lambda: "old")
    d.register_or_replace("x", lambda: "new")
    result = d.dispatch("x", {})
    assert result.value == "new"


def test_register_or_replace_new():
    d = ToolDispatcher()
    d.register_or_replace("y", lambda: 42)
    assert d.dispatch("y", {}).value == 42


def test_unregister():
    d = ToolDispatcher()
    d.register("x", lambda: None)
    d.unregister("x")
    assert not d.has("x")


def test_unregister_missing_raises():
    d = ToolDispatcher()
    with pytest.raises(KeyError):
        d.unregister("ghost")


# ---------------------------------------------------------------------------
# Query
# ---------------------------------------------------------------------------


def test_has_true():
    d = ToolDispatcher()
    d.register("x", lambda: None)
    assert d.has("x") is True


def test_has_false():
    d = ToolDispatcher()
    assert d.has("x") is False


def test_names_sorted():
    d = ToolDispatcher()
    d.register("zebra", lambda: None)
    d.register("apple", lambda: None)
    d.register("mango", lambda: None)
    assert d.names() == ["apple", "mango", "zebra"]


def test_count():
    d = ToolDispatcher()
    d.register("a", lambda: None)
    d.register("b", lambda: None)
    assert d.count() == 2
    assert len(d) == 2


def test_handler_returns_callable():
    d = ToolDispatcher()
    fn = lambda: "hi"  # noqa: E731
    d.register("x", fn)
    assert d.handler("x") is fn


def test_handler_missing_raises():
    d = ToolDispatcher()
    with pytest.raises(KeyError):
        d.handler("ghost")


def test_clear():
    d = ToolDispatcher()
    d.register("a", lambda: None)
    d.register("b", lambda: None)
    d.clear()
    assert d.count() == 0
    assert d.names() == []


# ---------------------------------------------------------------------------
# Dispatch — success cases
# ---------------------------------------------------------------------------


def test_dispatch_basic():
    d = ToolDispatcher()
    d.register("greet", lambda name: f"Hello, {name}!")
    result = d.dispatch("greet", {"name": "Alice"})
    assert result.ok is True
    assert result.value == "Hello, Alice!"
    assert result.tool_name == "greet"


def test_dispatch_no_args():
    d = ToolDispatcher()
    d.register("ping", lambda: "pong")
    result = d.dispatch("ping")
    assert result.ok
    assert result.value == "pong"


def test_dispatch_none_args():
    d = ToolDispatcher()
    d.register("ping", lambda: "pong")
    result = d.dispatch("ping", None)
    assert result.ok
    assert result.value == "pong"


def test_dispatch_int_return():
    d = ToolDispatcher()
    d.register("add", lambda a, b: a + b)
    result = d.dispatch("add", {"a": 3, "b": 4})
    assert result.value == 7


def test_dispatch_dict_return():
    d = ToolDispatcher()
    d.register("info", lambda: {"status": "ok"})
    result = d.dispatch("info", {})
    assert result.value == {"status": "ok"}


def test_dispatch_none_return():
    d = ToolDispatcher()
    d.register("noop", lambda: None)
    result = d.dispatch("noop", {})
    assert result.ok
    assert result.value is None


# ---------------------------------------------------------------------------
# Dispatch — error cases
# ---------------------------------------------------------------------------


def test_dispatch_unknown_tool():
    d = ToolDispatcher()
    result = d.dispatch("no_such_tool", {})
    assert result.ok is False
    assert "no_such_tool" in result.error


def test_dispatch_handler_raises_caught():
    d = ToolDispatcher()
    d.register("boom", lambda: 1 / 0)
    result = d.dispatch("boom", {})
    assert result.ok is False
    assert "ZeroDivisionError" in result.error
    assert isinstance(result.exception, ZeroDivisionError)


def test_dispatch_handler_raises_uncaught():
    d = ToolDispatcher(catch_errors=False)
    d.register("boom", lambda: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        d.dispatch("boom", {})


def test_dispatch_bad_arg_caught():
    d = ToolDispatcher()
    d.register("typed", lambda x: x + 1)
    result = d.dispatch("typed", {"x": "not_an_int"})
    assert result.ok is False
    assert result.exception is not None


def test_dispatch_missing_required_arg():
    d = ToolDispatcher()
    d.register("needs_arg", lambda x: x)
    result = d.dispatch("needs_arg", {})
    assert result.ok is False


# ---------------------------------------------------------------------------
# dispatch_many
# ---------------------------------------------------------------------------


def test_dispatch_many_all_ok():
    d = ToolDispatcher()
    d.register("double", lambda x: x * 2)
    d.register("square", lambda x: x * x)
    results = d.dispatch_many([
        {"name": "double", "args": {"x": 3}},
        {"name": "square", "args": {"x": 4}},
    ])
    assert len(results) == 2
    assert results[0].value == 6
    assert results[1].value == 16


def test_dispatch_many_partial_failure():
    d = ToolDispatcher()
    d.register("ok_tool", lambda: "ok")
    results = d.dispatch_many([
        {"name": "ok_tool", "args": {}},
        {"name": "missing_tool", "args": {}},
    ])
    assert results[0].ok is True
    assert results[1].ok is False


def test_dispatch_many_empty():
    d = ToolDispatcher()
    assert d.dispatch_many([]) == []


def test_dispatch_many_no_args_key():
    d = ToolDispatcher()
    d.register("ping", lambda: "pong")
    results = d.dispatch_many([{"name": "ping"}])
    assert results[0].ok
    assert results[0].value == "pong"


def test_dispatch_many_missing_name():
    d = ToolDispatcher()
    results = d.dispatch_many([{"args": {}}])
    assert results[0].ok is False


# ---------------------------------------------------------------------------
# Repr and config
# ---------------------------------------------------------------------------


def test_repr():
    d = ToolDispatcher()
    d.register("a", lambda: None)
    r = repr(d)
    assert "tools=1" in r
    assert "catch_errors=True" in r


def test_catch_errors_false_repr():
    d = ToolDispatcher(catch_errors=False)
    assert "catch_errors=False" in repr(d)
