"""Tests for agent_tool_dispatcher.

These tests use only the Python standard-library ``unittest`` framework so they
run with no third-party dependencies::

    python3 -m unittest discover -s tests
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

# This project uses a ``src/`` layout. When the package has not been installed
# (e.g. running ``python3 -m unittest discover -s tests`` directly), make the
# ``src`` directory importable so the tests exercise the real source tree.
_SRC = Path(__file__).resolve().parent.parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from agent_tool_dispatcher import (  # noqa: E402
    DispatchError,
    DispatchResult,
    ToolDispatcher,
)

# ---------------------------------------------------------------------------
# DispatchResult
# ---------------------------------------------------------------------------


class TestDispatchResult(unittest.TestCase):
    def test_ok(self):
        r = DispatchResult(tool_name="search", ok=True, value="result")
        self.assertIs(r.ok, True)
        self.assertEqual(r.value, "result")
        self.assertEqual(r.error, "")
        self.assertIsNone(r.exception)
        self.assertEqual(r.traceback, "")

    def test_failed(self):
        r = DispatchResult(tool_name="search", ok=False, error="oops")
        self.assertIs(r.ok, False)
        self.assertEqual(r.error, "oops")

    def test_to_dict_ok(self):
        r = DispatchResult(tool_name="add", ok=True, value=42)
        d = r.to_dict()
        self.assertEqual(d["tool_name"], "add")
        self.assertIs(d["ok"], True)
        self.assertEqual(d["value"], 42)
        self.assertEqual(d["error"], "")
        self.assertEqual(d["traceback"], "")

    def test_to_dict_failed(self):
        r = DispatchResult(tool_name="x", ok=False, error="bad")
        d = r.to_dict()
        self.assertIs(d["ok"], False)
        self.assertEqual(d["error"], "bad")

    def test_to_dict_omits_exception(self):
        # Exception instances are not JSON serialisable, so to_dict must not
        # leak them into the serialised output.
        r = DispatchResult(
            tool_name="x", ok=False, error="bad", exception=ValueError("bad")
        )
        d = r.to_dict()
        self.assertNotIn("exception", d)

    def test_to_dict_is_json_serialisable(self):
        import json

        r = DispatchResult(
            tool_name="x",
            ok=False,
            error="ValueError: bad",
            exception=ValueError("bad"),
            traceback="Traceback ...",
        )
        # Must not raise even though an exception instance is attached.
        json.dumps(r.to_dict())

    def test_repr_ok(self):
        r = DispatchResult(tool_name="search", ok=True)
        self.assertIn("ok=True", repr(r))
        self.assertIn("search", repr(r))

    def test_repr_failed(self):
        r = DispatchResult(tool_name="x", ok=False, error="msg")
        self.assertIn("ok=False", repr(r))
        self.assertIn("msg", repr(r))


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------


class TestRegistration(unittest.TestCase):
    def test_register_direct(self):
        d = ToolDispatcher()
        d.register("greet", lambda name: f"Hello, {name}!")
        self.assertTrue(d.has("greet"))

    def test_register_decorator(self):
        d = ToolDispatcher()

        @d.register("add")
        def add(a: int, b: int) -> int:
            return a + b

        self.assertTrue(d.has("add"))
        self.assertEqual(add(1, 2), 3)  # decorator returns the fn unchanged

    def test_register_duplicate_raises(self):
        d = ToolDispatcher()
        d.register("x", lambda: None)
        with self.assertRaises(DispatchError):
            d.register("x", lambda: None)

    def test_register_decorator_duplicate_raises(self):
        d = ToolDispatcher()
        d.register("x", lambda: None)
        with self.assertRaises(DispatchError):

            @d.register("x")
            def _other():
                return None

    def test_register_empty_name_raises(self):
        d = ToolDispatcher()
        with self.assertRaises(DispatchError):
            d.register("", lambda: None)

    def test_register_non_callable_raises(self):
        d = ToolDispatcher()
        with self.assertRaises(DispatchError):
            d.register("x", 123)  # type: ignore[arg-type]

    def test_register_or_replace_non_callable_raises(self):
        d = ToolDispatcher()
        with self.assertRaises(DispatchError):
            d.register_or_replace("x", "not callable")  # type: ignore[arg-type]

    def test_register_or_replace_empty_name_raises(self):
        d = ToolDispatcher()
        with self.assertRaises(DispatchError):
            d.register_or_replace("", lambda: None)

    def test_register_or_replace(self):
        d = ToolDispatcher()
        d.register("x", lambda: "old")
        d.register_or_replace("x", lambda: "new")
        result = d.dispatch("x", {})
        self.assertEqual(result.value, "new")

    def test_register_or_replace_new(self):
        d = ToolDispatcher()
        d.register_or_replace("y", lambda: 42)
        self.assertEqual(d.dispatch("y", {}).value, 42)

    def test_unregister(self):
        d = ToolDispatcher()
        d.register("x", lambda: None)
        d.unregister("x")
        self.assertFalse(d.has("x"))

    def test_unregister_missing_raises(self):
        d = ToolDispatcher()
        with self.assertRaises(KeyError):
            d.unregister("ghost")


# ---------------------------------------------------------------------------
# Query
# ---------------------------------------------------------------------------


class TestQuery(unittest.TestCase):
    def test_has_true(self):
        d = ToolDispatcher()
        d.register("x", lambda: None)
        self.assertIs(d.has("x"), True)

    def test_has_false(self):
        d = ToolDispatcher()
        self.assertIs(d.has("x"), False)

    def test_names_sorted(self):
        d = ToolDispatcher()
        d.register("zebra", lambda: None)
        d.register("apple", lambda: None)
        d.register("mango", lambda: None)
        self.assertEqual(d.names(), ["apple", "mango", "zebra"])

    def test_count(self):
        d = ToolDispatcher()
        d.register("a", lambda: None)
        d.register("b", lambda: None)
        self.assertEqual(d.count(), 2)
        self.assertEqual(len(d), 2)

    def test_handler_returns_callable(self):
        d = ToolDispatcher()

        def fn():
            return "hi"

        d.register("x", fn)
        self.assertIs(d.handler("x"), fn)

    def test_handler_missing_raises(self):
        d = ToolDispatcher()
        with self.assertRaises(KeyError):
            d.handler("ghost")

    def test_clear(self):
        d = ToolDispatcher()
        d.register("a", lambda: None)
        d.register("b", lambda: None)
        d.clear()
        self.assertEqual(d.count(), 0)
        self.assertEqual(d.names(), [])


# ---------------------------------------------------------------------------
# Dispatch — success cases
# ---------------------------------------------------------------------------


class TestDispatchSuccess(unittest.TestCase):
    def test_basic(self):
        d = ToolDispatcher()
        d.register("greet", lambda name: f"Hello, {name}!")
        result = d.dispatch("greet", {"name": "Alice"})
        self.assertIs(result.ok, True)
        self.assertEqual(result.value, "Hello, Alice!")
        self.assertEqual(result.tool_name, "greet")

    def test_no_args(self):
        d = ToolDispatcher()
        d.register("ping", lambda: "pong")
        result = d.dispatch("ping")
        self.assertTrue(result.ok)
        self.assertEqual(result.value, "pong")

    def test_none_args(self):
        d = ToolDispatcher()
        d.register("ping", lambda: "pong")
        result = d.dispatch("ping", None)
        self.assertTrue(result.ok)
        self.assertEqual(result.value, "pong")

    def test_int_return(self):
        d = ToolDispatcher()
        d.register("add", lambda a, b: a + b)
        result = d.dispatch("add", {"a": 3, "b": 4})
        self.assertEqual(result.value, 7)

    def test_dict_return(self):
        d = ToolDispatcher()
        d.register("info", lambda: {"status": "ok"})
        result = d.dispatch("info", {})
        self.assertEqual(result.value, {"status": "ok"})

    def test_none_return(self):
        d = ToolDispatcher()
        d.register("noop", lambda: None)
        result = d.dispatch("noop", {})
        self.assertTrue(result.ok)
        self.assertIsNone(result.value)

    def test_default_arg_used(self):
        d = ToolDispatcher()
        d.register("search", lambda query, limit=10: (query, limit))
        result = d.dispatch("search", {"query": "x"})
        self.assertEqual(result.value, ("x", 10))


# ---------------------------------------------------------------------------
# Dispatch — error cases
# ---------------------------------------------------------------------------


class TestDispatchErrors(unittest.TestCase):
    def test_unknown_tool(self):
        d = ToolDispatcher()
        result = d.dispatch("no_such_tool", {})
        self.assertIs(result.ok, False)
        self.assertIn("no_such_tool", result.error)

    def test_handler_raises_caught(self):
        d = ToolDispatcher()
        d.register("boom", lambda: 1 / 0)
        result = d.dispatch("boom", {})
        self.assertIs(result.ok, False)
        self.assertIn("ZeroDivisionError", result.error)
        self.assertIsInstance(result.exception, ZeroDivisionError)

    def test_handler_raises_value_is_none(self):
        # On failure, ``value`` must stay None (the traceback belongs in the
        # dedicated ``traceback`` field, not in ``value``).
        d = ToolDispatcher()
        d.register("boom", lambda: 1 / 0)
        result = d.dispatch("boom", {})
        self.assertIsNone(result.value)

    def test_handler_raises_populates_traceback(self):
        d = ToolDispatcher()
        d.register("boom", lambda: 1 / 0)
        result = d.dispatch("boom", {})
        self.assertIn("ZeroDivisionError", result.traceback)
        self.assertIn("Traceback", result.traceback)

    def test_handler_raises_uncaught(self):
        d = ToolDispatcher(catch_errors=False)
        d.register("boom", lambda: 1 / 0)
        with self.assertRaises(ZeroDivisionError):
            d.dispatch("boom", {})

    def test_bad_arg_caught(self):
        d = ToolDispatcher()
        d.register("typed", lambda x: x + 1)
        result = d.dispatch("typed", {"x": "not_an_int"})
        self.assertIs(result.ok, False)
        self.assertIsNotNone(result.exception)

    def test_missing_required_arg(self):
        d = ToolDispatcher()
        d.register("needs_arg", lambda x: x)
        result = d.dispatch("needs_arg", {})
        self.assertIs(result.ok, False)

    def test_unexpected_arg_caught(self):
        d = ToolDispatcher()
        d.register("ping", lambda: "pong")
        result = d.dispatch("ping", {"unexpected": 1})
        self.assertIs(result.ok, False)
        self.assertIsInstance(result.exception, TypeError)


# ---------------------------------------------------------------------------
# dispatch_many
# ---------------------------------------------------------------------------


class TestDispatchMany(unittest.TestCase):
    def test_all_ok(self):
        d = ToolDispatcher()
        d.register("double", lambda x: x * 2)
        d.register("square", lambda x: x * x)
        results = d.dispatch_many(
            [
                {"name": "double", "args": {"x": 3}},
                {"name": "square", "args": {"x": 4}},
            ]
        )
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].value, 6)
        self.assertEqual(results[1].value, 16)

    def test_partial_failure(self):
        d = ToolDispatcher()
        d.register("ok_tool", lambda: "ok")
        results = d.dispatch_many(
            [
                {"name": "ok_tool", "args": {}},
                {"name": "missing_tool", "args": {}},
            ]
        )
        self.assertIs(results[0].ok, True)
        self.assertIs(results[1].ok, False)

    def test_empty(self):
        d = ToolDispatcher()
        self.assertEqual(d.dispatch_many([]), [])

    def test_no_args_key(self):
        d = ToolDispatcher()
        d.register("ping", lambda: "pong")
        results = d.dispatch_many([{"name": "ping"}])
        self.assertTrue(results[0].ok)
        self.assertEqual(results[0].value, "pong")

    def test_missing_name(self):
        d = ToolDispatcher()
        results = d.dispatch_many([{"args": {}}])
        self.assertIs(results[0].ok, False)

    def test_preserves_order(self):
        d = ToolDispatcher()
        d.register("echo", lambda v: v)
        results = d.dispatch_many(
            [{"name": "echo", "args": {"v": i}} for i in range(5)]
        )
        self.assertEqual([r.value for r in results], [0, 1, 2, 3, 4])


# ---------------------------------------------------------------------------
# Repr and config
# ---------------------------------------------------------------------------


class TestReprConfig(unittest.TestCase):
    def test_repr(self):
        d = ToolDispatcher()
        d.register("a", lambda: None)
        r = repr(d)
        self.assertIn("tools=1", r)
        self.assertIn("catch_errors=True", r)

    def test_catch_errors_false_repr(self):
        d = ToolDispatcher(catch_errors=False)
        self.assertIn("catch_errors=False", repr(d))


if __name__ == "__main__":
    unittest.main()
