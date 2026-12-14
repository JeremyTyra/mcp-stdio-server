"""A minimal Model Context Protocol (MCP) server over stdio, standard library only."""
import inspect
import json
import sys
import types
from collections.abc import Callable
from typing import Any, Union, get_args, get_origin, get_type_hints

PROTOCOL_VERSION = "2024-11-05"

_JSON_TYPES = {int: "integer", float: "number", str: "string", bool: "boolean", list: "array", dict: "object"}


def _json_type(hint: Any) -> str:
    """Map a Python type hint to a JSON Schema type; unknown hints fall back to "string"."""
    origin = get_origin(hint)
    if origin in (Union, types.UnionType):
        members = [a for a in get_args(hint) if a is not type(None)]
        return _json_type(members[0]) if len(members) == 1 else "string"
    return _JSON_TYPES.get(origin or hint, "string")


def _error(msg_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


class RpcError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


class Server:
    def __init__(self, name: str, version: str = "0.1.0"):
        self.name, self.version = name, version
        self._tools: dict[str, tuple[Callable, dict]] = {}

    def tool(self, fn=None, *, name: str | None = None, description: str | None = None):
        """Register a function as a tool. The JSON schema is derived from its type hints."""
        def register(f):
            hints = get_type_hints(f)
            props, required = {}, []
            for p in inspect.signature(f).parameters.values():
                props[p.name] = {"type": _json_type(hints.get(p.name))}
                if p.default is inspect.Parameter.empty:
                    required.append(p.name)
            tool_name = name or f.__name__
            self._tools[tool_name] = (f, {
                "name": tool_name,
                "description": description or inspect.getdoc(f) or "",
                "inputSchema": {"type": "object", "properties": props, "required": required},
            })
            return f
        return register(fn) if fn else register

    def handle(self, msg: Any) -> dict | None:
        """Handle one JSON-RPC message. Returns None for notifications."""
        if not isinstance(msg, dict) or not isinstance(msg.get("method"), str):
            return _error(None, -32600, "Invalid Request")
        msg_id = msg.get("id")
        if msg_id is None:
            return None
        params = msg.get("params")
        if params is not None and not isinstance(params, dict):
            return _error(msg_id, -32602, "params must be an object")
        try:
            result = self._dispatch(msg["method"], params or {})
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}
        except RpcError as err:
            return _error(msg_id, err.code, err.message)

    def _dispatch(self, method: str | None, params: dict) -> Any:
        if method == "initialize":
            return {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": self.name, "version": self.version},
            }
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": [spec for _, spec in self._tools.values()]}
        if method == "tools/call":
            tool = self._tools.get(params.get("name"))
            if tool is None:
                raise RpcError(-32602, f"Unknown tool: {params.get('name')}")
            arguments = params.get("arguments") or {}
            if not isinstance(arguments, dict):
                raise RpcError(-32602, "arguments must be an object")
            try:
                value = tool[0](**arguments)
                return {"content": [{"type": "text", "text": str(value)}], "isError": False}
            except Exception as exc:  # tool failures are reported to the model, not the transport
                return {"content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}], "isError": True}
        raise RpcError(-32601, f"Method not found: {method}")

    def serve(self, stdin=None, stdout=None) -> None:
        """Run the newline-delimited JSON-RPC loop until stdin closes."""
        stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
        for line in stdin:
            if not line.strip():
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                response = _error(None, -32700, "Parse error")
            else:
                if isinstance(payload, list):  # JSON-RPC batch
                    if not payload:
                        response = _error(None, -32600, "Invalid Request")
                    else:
                        replies = [r for r in (self.handle(m) for m in payload) if r is not None]
                        response = replies or None
                else:
                    response = self.handle(payload)
            if response is not None:
                stdout.write(json.dumps(response) + "\n")
                stdout.flush()
