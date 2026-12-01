"""Integration tests for Streamable HTTP MCP transport lifecycle."""
from __future__ import annotations

import asyncio
import socket

import pytest
import uvicorn

from backend.app.mcp.manager import MCPClientManager
from backend.app.mcp.models import ServerStatusEnum, TransportTypeEnum
from backend.app.mcp.test_server import get_test_mcp_app


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.mark.asyncio
async def test_streamable_http_connect_discover_call_and_disconnect():
    port = _find_free_port()
    app = get_test_mcp_app()
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
    )
    server = uvicorn.Server(config)
    server_task = asyncio.create_task(server.serve())

    for _ in range(100):
        if server.started:
            break
        await asyncio.sleep(0.05)
    assert server.started, "Test Streamable HTTP MCP server did not start in time"

    manager = MCPClientManager()
    server_id = "test-http-1"
    try:
        tools = await manager.connect_server(
            server_id=server_id,
            server_name="Local Test Server (HTTP)",
            transport_type=TransportTypeEnum.STREAMABLE_HTTP,
            url=f"http://127.0.0.1:{port}/mcp",
        )
        tool_names = {tool.name for tool in tools}
        assert {"calculate", "get_current_time", "echo"} <= tool_names
        assert manager.is_connected(server_id)

        calc_res = await manager.call_tool(
            server_id_or_name=server_id,
            tool_name="calculate",
            arguments={"expression": "6 * 7"},
        )
        assert calc_res["server_id"] == server_id
        assert calc_res["is_error"] is False
        assert "42" in calc_res["text"]

        echo_res = await manager.call_tool(
            server_id_or_name=server_id,
            tool_name="echo",
            arguments={"message": "HTTP transport ok"},
        )
        assert echo_res["is_error"] is False
        assert "HTTP transport ok" in echo_res["text"]

        await manager.disconnect_server(server_id)
        assert not manager.is_connected(server_id)
        assert manager.get_server_status(server_id)["status"] == ServerStatusEnum.DISCONNECTED
    finally:
        await manager.cleanup_all()
        server.should_exit = True
        await server_task
