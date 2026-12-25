from fastmcp import Client, FastMCP

import adaptive_mcp.client as client_mod
import adaptive_mcp.tools.request as request_tool
from adaptive_mcp.client import AdaptiveClient
from adaptive_mcp.config import Config


async def test_adaptive_request_registered_and_forwards(monkeypatch):
    seen = {}

    async def fake_execute_request(path, params=None):
        seen["path"] = path
        seen["params"] = params
        return {"ok": True}

    monkeypatch.setattr(request_tool, "execute_request", fake_execute_request)

    mcp = FastMCP(name="test")
    request_tool.register(mcp)
    tools = {t.name: t for t in await mcp.list_tools()}
    assert "adaptive_request" in tools

    out = await tools["adaptive_request"].fn(path="/v2/groups", params={"page_size": 5})
    assert out == {"ok": True}
    assert seen["path"] == "/v2/groups"
    assert seen["params"] == {"page_size": 5}


async def test_adaptive_request_accepts_stringified_params(monkeypatch, httpx_mock):
    """The MCP client may stringify the params object; the tool must accept it.

    Called through the MCP client: ``.fn`` would skip the parameter validation.
    """
    config = Config(
        api_key="tok",
        base_url="https://api.example.com",
        timeout=5.0,
        log_level="INFO",
        http_host="127.0.0.1",
        http_port=8765,
    )
    client = AdaptiveClient(config)
    monkeypatch.setattr(client_mod, "_client", client)
    httpx_mock.add_response(json={})

    mcp = FastMCP(name="test")
    request_tool.register(mcp)
    async with Client(mcp) as caller:
        await caller.call_tool(
            "adaptive_request", {"path": "/v2/groups", "params": '{"page_size": 5}'}
        )
    assert str(httpx_mock.get_request().url) == "https://api.example.com/v2/groups?page_size=5"
    await client.close()
