"""A minimal Model Context Protocol (MCP) server over stdio, standard library only."""
import inspect
import json
import sys
from typing import Any, Callable, get_type_hints

PROTOCOL_VERSION = "2024-11-05"

_JSON_TYPES = {int: "integer", float: "number", str: "string", bool: "boolean", list: "array", dict: "object"}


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
                props[p.name] = {"type": _JSON_TYPES.get(hints.get(p.name), "string")}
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

    def handle(self, msg: dict) -> dict | None:
        """Handle one JSON-RPC message. Returns None for notifications."""
        msg_id = msg.get("id")
        if msg_id is None:
            return None
        try:
            result = self._dispatch(msg.get("method"), msg.get("params") or {})
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}
        except RpcError as err:
            return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": err.code, "message": err.message}}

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
            try:
                value = tool[0](**(params.get("arguments") or {}))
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
                response = self.handle(json.loads(line))
            except json.JSONDecodeError:
                response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            if response is not None:
                stdout.write(json.dumps(response) + "\n")
                stdout.flush()
