# agent-tool-dispatcher

Map tool names to Python handler functions and dispatch by name with error isolation. Zero dependencies.

## Install

```bash
pip install agent-tool-dispatcher
```

## Usage

```python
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
print(result.error)   # ""

# Unknown tool
result = dispatcher.dispatch("no_such_tool", {})
print(result.ok)      # False
print(result.error)   # "Tool not registered: 'no_such_tool'"
```

## Dispatch many

```python
results = dispatcher.dispatch_many([
    {"name": "search", "args": {"query": "hello"}},
    {"name": "add", "args": {"a": 1, "b": 2}},
])
for r in results:
    print(r.tool_name, r.ok, r.value)
```

## Error handling

By default, exceptions from handlers are caught and returned as failed results:

```python
@dispatcher.register("risky")
def risky():
    raise ValueError("something went wrong")

result = dispatcher.dispatch("risky", {})
result.ok         # False
result.value      # None  (never holds a value on failure)
result.error      # "ValueError: something went wrong"
result.exception  # ValueError instance
result.traceback  # full formatted traceback string
```

On failure, `value` stays `None` and the formatted traceback is available in the
dedicated `traceback` field, so `value` always means "the handler's return
value" and nothing else.

Set `catch_errors=False` to let exceptions propagate:

```python
dispatcher = ToolDispatcher(catch_errors=False)
```

## API

### Registration

```python
# Decorator
@dispatcher.register("name")
def handler(**kwargs): ...

# Direct
dispatcher.register("name", handler_fn)
dispatcher.register_or_replace("name", new_fn)
dispatcher.unregister("name")
dispatcher.clear()
```

### Query

```python
dispatcher.has("name")       # bool
dispatcher.names()           # sorted list
dispatcher.count()           # int
dispatcher.handler("name")   # raw callable
```

### Dispatch

```python
result = dispatcher.dispatch("name", {"arg": "val"})
result.ok          # bool
result.value       # return value from handler (None if not ok)
result.error       # error message (if not ok)
result.exception   # exception instance (if not ok)
result.traceback   # formatted traceback string (if a handler raised)
result.to_dict()   # JSON-serialisable dict (excludes the exception object)
```

## DispatchResult fields

| Field | Description |
|-------|-------------|
| `tool_name` | Name of the dispatched tool |
| `ok` | `True` if the handler returned normally |
| `value` | Handler return value (`None` when `ok` is `False`) |
| `error` | Error message string, e.g. `"ValueError: bad input"` (if not ok) |
| `exception` | Original exception instance (if a handler raised and was caught) |
| `traceback` | Formatted traceback string (if a handler raised and was caught) |

`to_dict()` returns the JSON-serialisable fields (`tool_name`, `ok`, `value`,
`error`, `traceback`) and omits the `exception` object.

## Development

Run the test suite with the standard library — no third-party dependencies are
required:

```bash
python3 -m unittest discover -s tests
```

Optional linting (requires [ruff](https://docs.astral.sh/ruff/)):

```bash
pip install -e ".[dev]"
ruff check src tests
```

## License

MIT
