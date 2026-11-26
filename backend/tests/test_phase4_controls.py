import asyncio
import pytest
from backend.app.approvals.manager import ApprovalManager
from backend.app.execution.manager import ExecutionManager

@pytest.mark.asyncio
async def test_approval_manager_resolves_user_decision():
    manager = ApprovalManager(timeout_seconds=1)
    notified = asyncio.Event()
    async def notify(payload):
        assert payload["execution_id"] == "exec-1"
        notified.set()
    task = asyncio.create_task(manager.request(execution_id="exec-1", payload={}, notify=notify, scope="test"))
    await notified.wait()
    assert await manager.resolve("exec-1", True) is True
    assert await task is True

@pytest.mark.asyncio
async def test_approval_manager_expires_request():
    manager = ApprovalManager(timeout_seconds=0.01)
    async def notify(_):
        return None
    result = await manager.request(execution_id="exec-expire", payload={}, notify=notify)
    assert result is None

class FakeAudit:
    def __init__(self): self.records = []; self.updates = []
    async def create(self, **kwargs): self.records.append(kwargs); return "execution-1"
    async def update(self, execution_id, status, **kwargs): self.updates.append((status, kwargs))

class FakeApprovals:
    def __init__(self, result): self.result = result
    async def request(self, **kwargs): return self.result

class FakeMCP:
    def __init__(self): self.calls = 0
    async def call_tool(self, **kwargs):
        self.calls += 1
        return {"is_error": False, "structured_content": {"answer": 42}, "text": "42"}

class FakeTool:
    server_id = "server-1"
    server_name = "Test Server"
    name = "calculate"

@pytest.mark.asyncio
async def test_rejected_tool_never_reaches_mcp_server():
    audit, mcp = FakeAudit(), FakeMCP()
    manager = ExecutionManager(mcp, audit=audit, approvals=FakeApprovals(False))
    async def notify(_): pass
    result = await manager.execute_agent_tool(conversation_id="conv-1", tool=FakeTool(), arguments={"a": 1}, notify=notify)
    assert result["rejected"] is True
    assert mcp.calls == 0
    assert audit.updates[0][0] == "rejected"

@pytest.mark.asyncio
async def test_approved_tool_executes_and_is_audited():
    audit, mcp = FakeAudit(), FakeMCP()
    manager = ExecutionManager(mcp, audit=audit, approvals=FakeApprovals(True))
    async def notify(_): pass
    result = await manager.execute_agent_tool(conversation_id="conv-1", tool=FakeTool(), arguments={"a": 1}, notify=notify)
    assert result["ok"] is True
    assert mcp.calls == 1
    assert [status for status, _ in audit.updates] == ["approved", "running", "success"]
