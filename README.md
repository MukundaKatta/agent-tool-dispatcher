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
result.ok        # False
result.error     # "ValueError: something went wrong"
result.exception # ValueError instance
```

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
result.value       # return value from handler
result.error       # error message (if not ok)
result.exception   # exception instance (if not ok)
result.to_dict()   # JSON-serialisable dict
```

## DispatchResult fields

| Field | Description |
|-------|-------------|
| `tool_name` | Name of the dispatched tool |
| `ok` | `True` if the handler returned normally |
| `value` | Handler return value (if ok) |
| `error` | Error message string (if not ok) |
| `exception` | Original exception (if not ok) |

## License

MIT
