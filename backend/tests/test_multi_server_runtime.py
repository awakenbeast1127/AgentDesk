"""Integration tests for concurrent, isolated MCP server runtimes."""

import asyncio
import sys

import pytest

from backend.app.agents.orchestrator import AgentOrchestrator
from backend.app.mcp.manager import MCPClientManager
from backend.app.mcp.models import ServerStatusEnum, TransportTypeEnum


@pytest.mark.asyncio
async def test_two_stdio_servers_run_concurrently_and_remain_isolated():
    manager = MCPClientManager()
    server_a = {
        "server_id": "multi-server-a",
        "server_name": "Multi Server A",
        "transport_type": TransportTypeEnum.STDIO,
        "command": sys.executable,
        "args": ["-m", "backend.app.mcp.test_server"],
    }
    server_b = {
        "server_id": "multi-server-b",
        "server_name": "Multi Server B",
        "transport_type": TransportTypeEnum.STDIO,
        "command": sys.executable,
        "args": ["-m", "backend.app.mcp.test_server"],
    }

    try:
        # Both independent MCP processes must initialize at the same time.
        tools_a, tools_b = await asyncio.gather(
            manager.connect_server(**server_a),
            manager.connect_server(**server_b),
        )

        assert len(tools_a) == 3
        assert len(tools_b) == 3
        assert manager.is_connected(server_a["server_id"])
        assert manager.is_connected(server_b["server_id"])

        # The combined catalog must retain the origin of every same-named tool.
        catalog = manager.get_all_tools()
        assert len(catalog) == 6
        for tool_name in ("calculate", "get_current_time", "echo"):
            matches = [tool for tool in catalog if tool.name == tool_name]
            assert len(matches) == 2
            assert {tool.server_id for tool in matches} == {
                server_a["server_id"],
                server_b["server_id"],
            }

        # Gemini-facing function declarations must remain unique across servers.
        orchestrator = AgentOrchestrator(manager=manager, provider=object())
        declarations, registry = orchestrator._tool_definitions(catalog)
        function_names = [item["name"] for item in declarations]
        assert len(function_names) == 6
        assert len(set(function_names)) == 6
        assert len(registry) == 6

        # Execute identically named tools on both servers concurrently.
        result_a, result_b = await asyncio.gather(
            manager.call_tool(
                server_id_or_name=server_a["server_id"],
                tool_name="calculate",
                arguments={"expression": "10 + 5"},
            ),
            manager.call_tool(
                server_id_or_name=server_b["server_id"],
                tool_name="calculate",
                arguments={"expression": "20 + 7"},
            ),
        )
        assert result_a["server_id"] == server_a["server_id"]
        assert "15" in result_a["text"]
        assert result_b["server_id"] == server_b["server_id"]
        assert "27" in result_b["text"]

        # Removing A must not remove B's tools, session, or ability to execute.
        await manager.disconnect_server(server_a["server_id"])
        assert not manager.is_connected(server_a["server_id"])
        assert manager.is_connected(server_b["server_id"])
        assert manager.get_server_status(server_a["server_id"])["status"] == (
            ServerStatusEnum.DISCONNECTED
        )
        assert len(manager.get_server_tools(server_a["server_id"])) == 0
        assert len(manager.get_server_tools(server_b["server_id"])) == 3
        assert len(manager.get_all_tools()) == 3

        result_after_disconnect = await manager.call_tool(
            server_id_or_name=server_b["server_id"],
            tool_name="echo",
            arguments={"message": "Server B survived Server A"},
        )
        assert result_after_disconnect["server_id"] == server_b["server_id"]
        assert "Server B survived Server A" in result_after_disconnect["text"]

    finally:
        # Ensure subprocesses are closed even if an assertion fails.
        await manager.cleanup_all()
