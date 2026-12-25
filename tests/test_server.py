# tests/test_server.py
import fastmcp
import pytest
import uvicorn
from starlette.testclient import TestClient

from adaptive_mcp import server
from adaptive_mcp.config import reset_config_cache


async def test_build_server_registers_tools(monkeypatch):
    monkeypatch.setenv("ADAPTIVE_API_KEY", "tok")
    reset_config_cache()
    mcp = server.build_server()
    tools = {t.name: t for t in await mcp.list_tools()}
    assert "list_users" in tools
    assert "adaptive_request" in tools


def test_build_server_requires_api_key(monkeypatch):
    monkeypatch.delenv("ADAPTIVE_API_KEY", raising=False)
    reset_config_cache()
    from adaptive_mcp.config import ConfigError

    with pytest.raises(ConfigError):
        server.build_server()


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({}, 404),
        ({"Host": "attacker.example"}, 421),
        ({"Origin": "http://attacker.example"}, 403),
    ],
)
def test_http_transport_refuses_foreign_host_and_origin(monkeypatch, headers, status):
    # DNS rebinding: a web page can point its own hostname at 127.0.0.1 and call the tools.
    monkeypatch.setenv("ADAPTIVE_API_KEY", "tok")
    reset_config_cache()
    # The default before fastmcp 4.2.9, which is what Python 3.10 installs.
    monkeypatch.setattr(fastmcp.settings, "http_host_origin_protection", False)
    apps = []

    async def serve(self, sockets=None):
        apps.append(self.config.app)

    monkeypatch.setattr(uvicorn.Server, "serve", serve)
    monkeypatch.setattr("sys.argv", ["adaptive-mcp", "--transport", "http", "--host", "127.0.0.1"])
    assert server.main() == 0

    client = TestClient(apps[0], base_url="http://127.0.0.1:8765")
    # An unknown path answers 404 only when the request got past the guard.
    assert client.get("/unknown", headers=headers).status_code == status
