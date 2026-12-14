# mcp-stdio-server

A minimal [Model Context Protocol](https://modelcontextprotocol.io) server over stdio in about 100 lines of standard-library Python. Turn any typed function into an MCP tool; the JSON schema is derived from its type hints.

## Why

MCP SDKs are great, but it is easy to lose sight of what the protocol actually does. This project is a readable reference for the core loop: `initialize`, `tools/list`, `tools/call`, plus correct JSON-RPC error handling.

## Usage

```python
from minimcp import Server

server = Server("example")

@server.tool
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b

if __name__ == "__main__":
    server.serve()
```

Install with `pip install -e .` and point any MCP client at `python examples/server.py` as a stdio command.

## Behavior

- Tool schemas come from type hints (`int`, `float`, `str`, `bool`, `list`, `dict`); parameters without defaults are required.
- A tool that raises returns `isError: true` with the message, so the model can recover. Transport stays healthy.
- Unknown tool returns `-32602`, unknown method `-32601`, malformed JSON `-32700`.
- Notifications (no `id`) never get a response.
- Malformed requests (non-object, missing or non-string `method`) return `-32600`; non-object `params` or `arguments` return `-32602`.
- JSON-RPC batches are supported on the stdio loop.
- `list[str]`, `Optional[int]` and `int | None` map to `array` / `integer` in the generated schema.

## Scope

Implements tools only (no resources, prompts, or sampling) and newline-delimited JSON-RPC over stdio.

## Develop

```bash
pip install -e . pytest
pytest
```

## License

MIT
