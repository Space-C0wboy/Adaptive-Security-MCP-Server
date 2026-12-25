"""Security regressions, driven through the MCP client like a real caller."""

import json
import re

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

import adaptive_mcp.client as client_mod
from adaptive_mcp.config import ConfigError, reset_config_cache
from adaptive_mcp.server import build_server


@pytest.fixture(autouse=True)
async def _fresh_server(monkeypatch):

    monkeypatch.setattr(client_mod, "_client", None)
    monkeypatch.setattr(client_mod.random, "uniform", lambda _a, _b: 0)
    monkeypatch.setenv("ADAPTIVE_API_KEY", "dummy")
    monkeypatch.setenv("ADAPTIVE_BASE_URL", "https://api.example.com")
    reset_config_cache()
    yield
    await client_mod.shutdown_client()
    reset_config_cache()


@pytest.mark.parametrize(
    "path",
    [
        ".other.example/x",
        "@other.example/x",
        ":8443/x",
        "https://other.example/x",
        "",
        "/v2/users/../groups",
        "/v2/users/%2e%2e/groups",
        "/..;/..;/other",
        "/..;a=b/other",
        "/%2e%2e;/other",
        "/..%3b/other",
        "/%252e%252e/other",
        "/%25252e%25252e%25252fother",
        "/..%3Fx/other",
        "/%2e;x/other",
        "/a%" + "25" * 20 + "2e",
    ],
)
@pytest.mark.httpx_mock(assert_all_responses_were_requested=False)
async def test_request_tool_cannot_leave_the_api(httpx_mock, path):
    httpx_mock.add_response(json={})
    async with Client(build_server()) as mcp:
        with pytest.raises(ToolError):
            await mcp.call_tool("adaptive_request", {"path": path})
    assert httpx_mock.get_requests() == []


@pytest.mark.parametrize("params", [None, {"page_size": 5}])
@pytest.mark.httpx_mock(assert_all_responses_were_requested=False)
async def test_request_tool_refuses_a_query_in_the_path(httpx_mock, params):
    """httpx would replace it with ``params`` and return unfiltered data."""
    httpx_mock.add_response(json={})
    async with Client(build_server()) as mcp:
        with pytest.raises(ToolError, match="params"):
            await mcp.call_tool("adaptive_request", {"path": "/v2/e?user_id=abc", "params": params})
    assert httpx_mock.get_requests() == []


@pytest.mark.parametrize("params", ["user_id=abc", '{"user_id": "abc"', '["abc"]'])
@pytest.mark.httpx_mock(assert_all_responses_were_requested=False)
async def test_request_tool_refuses_params_that_are_not_an_object(httpx_mock, params):
    httpx_mock.add_response(json={})
    async with Client(build_server()) as mcp:
        with pytest.raises(ToolError, match="JSON object"):
            await mcp.call_tool("adaptive_request", {"path": "/v2/e", "params": params})
    assert httpx_mock.get_requests() == []


@pytest.mark.parametrize("params", ["", "null"])
async def test_request_tool_treats_blank_params_as_none(httpx_mock, params):
    httpx_mock.add_response(json={})
    async with Client(build_server()) as mcp:
        await mcp.call_tool("adaptive_request", {"path": "/v2/e", "params": params})
    assert httpx_mock.get_request().url.query == b""


async def test_request_tool_still_accepts_dots_in_query_and_names(httpx_mock):
    httpx_mock.add_response(json={})
    async with Client(build_server()) as mcp:
        await mcp.call_tool("adaptive_request", {"path": "/v2/a..b", "params": {"q": "../c"}})
    url = httpx_mock.get_request().url
    assert (url.host, url.path, url.params["q"]) == ("api.example.com", "/v2/a..b", "../c")


@pytest.mark.parametrize(
    "path", ["/a/50%25", "/a/x;v=1", "/a/..x;y", "/a/b%2Fc", "/a/100%", "/a/;x"]
)
async def test_request_tool_accepts_percent_and_semicolon_in_ids(httpx_mock, path):
    httpx_mock.add_response(json={})
    async with Client(build_server()) as mcp:
        await mcp.call_tool("adaptive_request", {"path": path})
    assert len(httpx_mock.get_requests()) == 1


async def _tools_with_path_arguments(mcp):
    """(tool name, path template, path argument names) for every generated tool that has any."""
    found = []
    for tool in await mcp.list_tools():
        match = re.search(r" GET (/\S*\{\S*)\.( |$)", tool.description)
        if match and tool.name != "adaptive_request":
            found.append((tool.name, match[1], re.findall(r"\{(\w+)\}", match[1])))
    return found


async def test_id_argument_stays_one_path_segment_in_every_tool(httpx_mock):
    httpx_mock.add_response(json={}, is_reusable=True)
    async with Client(build_server()) as mcp:
        tools = await _tools_with_path_arguments(mcp)
        # Tools whose schema names a path argument, found without the description.
        assert {name for name, _, _ in tools} == {
            t.name for t in await mcp.list_tools() if "Path param:" in json.dumps(t.input_schema)
        }
        assert len(tools) >= 8
        for name, template, args in tools:
            await mcp.call_tool(name, {arg: "a/b?x=1#c;d%" for arg in args})
            sent = httpx_mock.get_requests()[-1].url.raw_path.split(b"?")[0].decode()
            assert sent == re.sub(r"\{\w+\}", "a%2Fb%3Fx%3D1%23c%3Bd%25", template), name


@pytest.mark.parametrize("value", ["", "  ", "..", "../groups", "..;x", "%2e%2e", "enrollments"])
@pytest.mark.httpx_mock(assert_all_responses_were_requested=False)
async def test_bad_id_argument_sends_nothing_in_any_tool(httpx_mock, value):
    httpx_mock.add_response(json={}, is_reusable=True)
    async with Client(build_server()) as mcp:
        for name, _, args in await _tools_with_path_arguments(mcp):
            with pytest.raises(ToolError):
                await mcp.call_tool(name, dict.fromkeys(args, value))
    assert httpx_mock.get_requests() == []


@pytest.mark.parametrize("bad", ["\n", "\r", "\t", "\x7f"])
def test_control_character_in_key_fails_at_startup_without_echo(monkeypatch, bad):
    monkeypatch.setenv("ADAPTIVE_API_KEY", f"dummy{bad}rest")
    reset_config_cache()
    with pytest.raises(ConfigError) as ei:
        build_server()
    assert "dummy" not in str(ei.value) and "rest" not in str(ei.value)
