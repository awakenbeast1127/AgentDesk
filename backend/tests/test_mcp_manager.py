import sys
import pytest
import asyncio
from backend.app.mcp.manager import MCPClientManager
from backend.app.mcp.models import TransportTypeEnum, ServerStatusEnum

@pytest.mark.asyncio
async def test_mcp_manager_stdio_lifecycle():
    manager = MCPClientManager()
    server_id = "test-stdio-1"
    server_name = "Stdio Test Server"

    # 1. Connect via stdio to the test_server module
    tools = await manager.connect_server(
        server_id=server_id,
        server_name=server_name,
        transport_type=TransportTypeEnum.STDIO,
        command=sys.executable,
        args=["-m", "backend.app.mcp.test_server"]
    )

    assert len(tools) >= 3
    tool_names = [t.name for t in tools]
    assert "calculate" in tool_names
    assert "get_current_time" in tool_names
    assert "echo" in tool_names

    # Check status
    status_info = manager.get_server_status(server_id)
    assert status_info["status"] == ServerStatusEnum.CONNECTED
    assert status_info["tool_count"] == len(tools)
    assert manager.is_connected(server_id)

    # Check catalog aggregation
    catalog = manager.get_all_tools()
    assert any(t.name == "calculate" for t in catalog)
    search_res = manager.get_all_tools(search="calculate")
    assert len(search_res) == 1
    assert search_res[0].name == "calculate"

    # 2. Execute tools through client manager
    calc_res = await manager.call_tool(
        server_id_or_name=server_id,
        tool_name="calculate",
        arguments={"expression": "42 * 97"}
    )
    assert calc_res["is_error"] is False
    assert "4074" in calc_res["text"]

    echo_res = await manager.call_tool(
        server_id_or_name=server_name, # by name
        tool_name="echo",
        arguments={"message": "Phase 2 MCP Verified"}
    )
    assert echo_res["is_error"] is False
    assert "AgentDesk Echo: Phase 2 MCP Verified" in echo_res["text"]

    # 3. Disconnect
    await manager.disconnect_server(server_id)
    assert not manager.is_connected(server_id)
    assert len(manager.get_server_tools(server_id)) == 0
    assert len(manager.get_all_tools()) == 0

@pytest.mark.asyncio
async def test_mcp_manager_command_validation_security():
    manager = MCPClientManager()

    # Rejects empty command
    with pytest.raises(ValueError, match="cannot be empty"):
        await manager.connect_server(
            server_id="bad-1",
            server_name="Bad Server",
            transport_type="stdio",
            command=""
        )

    # Rejects dangerous shell metacharacters
    with pytest.raises(ValueError, match="disallowed shell character"):
        await manager.connect_server(
            server_id="bad-2",
            server_name="Injection Server",
            transport_type="stdio",
            command="python; rm -rf /"
        )

    with pytest.raises(ValueError, match="disallowed shell character"):
        await manager.connect_server(
            server_id="bad-3",
            server_name="Pipe Server",
            transport_type="stdio",
            command="python | cat"
        )

@pytest.mark.asyncio
async def test_mcp_manager_url_validation():
    manager = MCPClientManager()

    # Rejects empty URL
    with pytest.raises(ValueError, match="cannot be empty"):
        await manager.connect_server(
            server_id="bad-url-1",
            server_name="Bad URL",
            transport_type="streamable_http",
            url=""
        )

    # Rejects invalid scheme
    with pytest.raises(ValueError, match="http or https scheme"):
        await manager.connect_server(
            server_id="bad-url-2",
            server_name="FTP Server",
            transport_type="streamable_http",
            url="ftp://example.com/mcp"
        )

@pytest.mark.asyncio
async def test_mcp_manager_unconnected_tool_call():
    manager = MCPClientManager()
    with pytest.raises(RuntimeError, match="not connected"):
        await manager.call_tool("nonexistent-server", "some_tool", {})
