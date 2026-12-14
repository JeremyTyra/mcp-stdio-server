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


def test_invalid_requests_return_32600_not_crash():
    for bad in (42, "x", [], {"id": 1}, {"id": 1, "method": 5}):
        assert srv.handle(bad)["error"]["code"] == -32600


def test_non_object_params_and_arguments_are_invalid_params():
    assert srv.handle({"jsonrpc": "2.0", "id": 1, "method": "ping", "params": [1]})["error"]["code"] == -32602
    r = rpc("tools/call", {"name": "add", "arguments": [1, 2]})
    assert r["error"]["code"] == -32602


def test_schema_handles_generics_and_optionals():
    local = Server("t")

    @local.tool
    def f(items: list[str], limit: int | None = None, tag: str | None = None, ratio: float = 1.0) -> str:
        return ""

    props = local._tools["f"][1]["inputSchema"]["properties"]
    assert props["items"]["type"] == "array"
    assert props["limit"]["type"] == "integer"
    assert props["tag"]["type"] == "string"
    assert props["ratio"]["type"] == "number"


def test_serve_handles_batches_and_skips_notification_only_batches():
    out = io.StringIO()
    batch = [
        {"jsonrpc": "2.0", "id": 1, "method": "ping"},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "nope"},
    ]
    only_notes = [{"jsonrpc": "2.0", "method": "notifications/initialized"}]
    srv.serve(io.StringIO(json.dumps(batch) + "\n" + json.dumps(only_notes) + "\n[]\n"), out)
    lines = [json.loads(x) for x in out.getvalue().splitlines()]
    assert [r["id"] for r in lines[0]] == [1, 2] and lines[0][1]["error"]["code"] == -32601
    assert lines[1]["error"]["code"] == -32600 and len(lines) == 2
