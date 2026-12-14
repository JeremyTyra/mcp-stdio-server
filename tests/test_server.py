import io
import json

from minimcp import Server

srv = Server("demo")


@srv.tool
def add(a: int, b: int = 0) -> int:
    """Add two integers."""
    return a + b


@srv.tool
def boom() -> str:
    raise ValueError("nope")


def rpc(method, params=None, id=1):
    return srv.handle({"jsonrpc": "2.0", "id": id, "method": method, "params": params or {}})


def test_initialize():
    r = rpc("initialize")["result"]
    assert r["serverInfo"]["name"] == "demo" and "tools" in r["capabilities"]


def test_list_tools_schema_from_type_hints():
    tools = {t["name"]: t for t in rpc("tools/list")["result"]["tools"]}
    schema = tools["add"]["inputSchema"]
    assert schema["properties"]["a"]["type"] == "integer"
    assert schema["required"] == ["a"]
    assert tools["add"]["description"] == "Add two integers."


def test_call_tool():
    r = rpc("tools/call", {"name": "add", "arguments": {"a": 2, "b": 3}})["result"]
    assert r["content"][0]["text"] == "5" and not r["isError"]


def test_tool_exception_becomes_error_result():
    r = rpc("tools/call", {"name": "boom"})["result"]
    assert r["isError"] and "ValueError" in r["content"][0]["text"]


def test_unknown_tool_and_method():
    assert rpc("tools/call", {"name": "missing"})["error"]["code"] == -32602
    assert rpc("nope")["error"]["code"] == -32601


def test_notifications_get_no_response():
    assert srv.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_serve_loop_handles_parse_errors():
    out = io.StringIO()
    inp = io.StringIO(json.dumps({"jsonrpc": "2.0", "id": 7, "method": "ping"}) + "\nnot json\n")
    srv.serve(inp, out)
    lines = [json.loads(x) for x in out.getvalue().splitlines()]
    assert lines[0]["id"] == 7 and lines[1]["error"]["code"] == -32700
