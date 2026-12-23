"""Security regressions, driven through the MCP client like a real caller."""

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
    ],
)
@pytest.mark.httpx_mock(assert_all_responses_were_requested=False)
async def test_request_tool_cannot_leave_the_api(httpx_mock, path):
    httpx_mock.add_response(json={})
    async with Client(build_server()) as mcp:
        with pytest.raises(ToolError):
            await mcp.call_tool("adaptive_request", {"path": path})
    assert httpx_mock.get_requests() == []


async def test_request_tool_still_accepts_dots_in_query_and_names(httpx_mock):
    httpx_mock.add_response(json={})
    async with Client(build_server()) as mcp:
        await mcp.call_tool("adaptive_request", {"path": "/v2/a..b", "params": {"q": "../c"}})
    url = httpx_mock.get_request().url
    assert (url.host, url.path, url.params["q"]) == ("api.example.com", "/v2/a..b", "../c")


async def test_id_argument_stays_one_path_segment(httpx_mock):
    httpx_mock.add_response(json={})
    async with Client(build_server()) as mcp:
        await mcp.call_tool("get_user", {"userId": "a/b?x=1#c"})
    assert httpx_mock.get_request().url.raw_path == b"/v2/users/a%2Fb%3Fx%3D1%23c"


@pytest.mark.parametrize("user_id", ["..", "../groups"])
@pytest.mark.httpx_mock(assert_all_responses_were_requested=False)
async def test_id_argument_cannot_climb(httpx_mock, user_id):
    httpx_mock.add_response(json={})
    async with Client(build_server()) as mcp:
        with pytest.raises(ToolError):
            await mcp.call_tool("get_user", {"userId": user_id})
    assert httpx_mock.get_requests() == []


@pytest.mark.parametrize("bad", ["\n", "\r", "\t", "\x7f"])
def test_control_character_in_key_fails_at_startup_without_echo(monkeypatch, bad):
    monkeypatch.setenv("ADAPTIVE_API_KEY", f"dummy{bad}rest")
    reset_config_cache()
    with pytest.raises(ConfigError) as ei:
        build_server()
    assert "dummy" not in str(ei.value) and "rest" not in str(ei.value)
