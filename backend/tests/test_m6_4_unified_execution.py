"""M6.4: cross-server approval, routing, and audit integration."""

import asyncio
import sys

import pytest

from backend.app.execution.manager import ExecutionManager
from backend.app.mcp.manager import MCPClientManager


class RecordingAudit:
    def __init__(self):
        self.created = []
        self.updated = []

    async def create(self, **kwargs):
        execution_id = f"exec-{len(self.created) + 1}"
        self.created.append((execution_id, kwargs))
        return execution_id

    async def update(self, execution_id, status, **kwargs):
        self.updated.append((execution_id, status, kwargs))


class ApproveAll:
    async def request(self, **kwargs):
        return True


class RejectAll:
    async def request(self, **kwargs):
        return False


@pytest.mark.asyncio
async def test_same_named_tools_route_to_correct_servers_and_audit_identity():
    manager = MCPClientManager()
    server_a = {
        "server_id": "m64-server-a",
        "server_name": "M64 Server A",
        "transport_type": "stdio",
        "command": sys.executable,
        "args": ["-m", "backend.app.mcp.test_server"],
    }
    server_b = {
        "server_id": "m64-server-b",
        "server_name": "M64 Server B",
        "transport_type": "stdio",
        "command": sys.executable,
        "args": ["-m", "backend.app.mcp.test_server"],
    }
    audit = RecordingAudit()
    execution = ExecutionManager(manager, audit=audit, approvals=ApproveAll())

    async def notify(_event):
        return None

    try:
        await asyncio.gather(
            manager.connect_server(**server_a),
            manager.connect_server(**server_b),
        )
        tools_a = {tool.name: tool for tool in manager.get_server_tools("m64-server-a")}
        tools_b = {tool.name: tool for tool in manager.get_server_tools("m64-server-b")}

        result_a, result_b = await asyncio.gather(
            execution.execute_agent_tool(
                conversation_id="conversation-1",
                tool=tools_a["calculate"],
                arguments={"expression": "4 * 5"},
                notify=notify,
            ),
            execution.execute_agent_tool(
                conversation_id="conversation-1",
                tool=tools_b["calculate"],
                arguments={"expression": "7 * 8"},
                notify=notify,
            ),
        )

        assert result_a["server_id"] == "m64-server-a"
        assert result_b["server_id"] == "m64-server-b"
        assert "20" in result_a["text"]
        assert "56" in result_b["text"]

        assert {row[1]["server_id"] for row in audit.created} == {
            "m64-server-a", "m64-server-b"
        }
        assert all(row[1]["tool_name"] == "calculate" for row in audit.created)
        assert [row[1] for row in audit.updated if row[1] in {"success", "error"}] == [
            "success", "success"
        ]
    finally:
        await manager.cleanup_all()


@pytest.mark.asyncio
async def test_rejection_is_server_scoped_and_never_dispatches():
    class NeverCallMCP:
        def __init__(self):
            self.calls = []

        async def call_tool(self, **kwargs):
            self.calls.append(kwargs)
            raise AssertionError("Rejected tool must never be dispatched")

    class Tool:
        server_id = "sensitive-server"
        server_name = "Sensitive Server"
        name = "delete_records"

    audit = RecordingAudit()
    mcp = NeverCallMCP()
    execution = ExecutionManager(mcp, audit=audit, approvals=RejectAll())

    async def notify(_event):
        return None

    result = await execution.execute_agent_tool(
        conversation_id="conversation-2",
        tool=Tool(),
        arguments={"all": True},
        notify=notify,
    )

    assert result["rejected"] is True
    assert result["server_id"] == "sensitive-server"
    assert mcp.calls == []
    assert audit.created[0][1]["server_id"] == "sensitive-server"
    assert any(status == "rejected" for _, status, _ in audit.updated)


@pytest.mark.asyncio
async def test_execution_rejects_mismatched_server_identity():
    class WrongServerMCP:
        async def call_tool(self, **kwargs):
            return {
                "server_id": "different-server",
                "is_error": False,
                "text": "should not be trusted",
            }

    class Tool:
        server_id = "expected-server"
        server_name = "Expected Server"
        name = "read"

    audit = RecordingAudit()
    execution = ExecutionManager(
        WrongServerMCP(), audit=audit, approvals=ApproveAll()
    )

    async def notify(_event):
        return None

    result = await execution.execute_agent_tool(
        conversation_id="conversation-3",
        tool=Tool(),
        arguments={},
        notify=notify,
    )

    assert result["ok"] is False
    assert "identity mismatch" in result["error"].lower()
    assert any(status == "error" for _, status, _ in audit.updated)
