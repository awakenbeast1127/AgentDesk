import asyncio
import aiosqlite
import pytest
from backend.app.activity.repository import ActivityRepository
from backend.app.approvals.manager import ApprovalManager, ApprovalOutcome
from backend.app.db.database import SCHEMA_SQL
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
    assert await task == ApprovalOutcome.APPROVED

@pytest.mark.asyncio
async def test_approval_manager_resolves_rejected_decision():
    manager = ApprovalManager(timeout_seconds=1)
    notified = asyncio.Event()
    async def notify(payload):
        assert payload["execution_id"] == "exec-reject"
        notified.set()
    task = asyncio.create_task(manager.request(execution_id="exec-reject", payload={}, notify=notify, scope="test"))
    await notified.wait()
    assert await manager.resolve("exec-reject", False) is True
    assert await task == ApprovalOutcome.REJECTED

@pytest.mark.asyncio
async def test_approval_manager_expires_request():
    manager = ApprovalManager(timeout_seconds=0.01)
    async def notify(_):
        return None
    result = await manager.request(execution_id="exec-expire", payload={}, notify=notify)
    assert result == ApprovalOutcome.EXPIRED

@pytest.mark.asyncio
async def test_approval_manager_cancel_scope_resolves_cancelled_and_isolates_scopes():
    manager = ApprovalManager(timeout_seconds=5)
    notified_a = asyncio.Event()
    notified_b = asyncio.Event()

    async def notify_a(_payload):
        notified_a.set()

    async def notify_b(_payload):
        notified_b.set()

    task_a = asyncio.create_task(manager.request(execution_id="exec-a", payload={}, notify=notify_a, scope="scope-a"))
    task_b = asyncio.create_task(manager.request(execution_id="exec-b", payload={}, notify=notify_b, scope="scope-b"))
    await asyncio.gather(notified_a.wait(), notified_b.wait())

    await manager.cancel_scope("scope-a")
    assert await task_a == ApprovalOutcome.CANCELLED
    assert not task_b.done()

    # Wrong scope cannot resolve scope-b's pending approval
    assert await manager.resolve("exec-b", True, scope="scope-a") is False
    assert not task_b.done()

    assert await manager.resolve("exec-b", True, scope="scope-b") is True
    assert await task_b == ApprovalOutcome.APPROVED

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
@pytest.mark.parametrize("approval_result", [ApprovalOutcome.REJECTED, False])
async def test_rejected_tool_never_reaches_mcp_server(approval_result):
    audit, mcp = FakeAudit(), FakeMCP()
    manager = ExecutionManager(mcp, audit=audit, approvals=FakeApprovals(approval_result))
    async def notify(_): pass
    result = await manager.execute_agent_tool(conversation_id="conv-1", tool=FakeTool(), arguments={"a": 1}, notify=notify)
    assert result["rejected"] is True
    assert mcp.calls == 0
    assert audit.updates == [("rejected", {"approval_decision": "rejected", "result": None, "error": "The user rejected this tool call. The tool was not executed.", "duration_ms": None})]

@pytest.mark.asyncio
async def test_cancelled_approval_never_reaches_mcp_server():
    audit, mcp = FakeAudit(), FakeMCP()
    events = []
    manager = ExecutionManager(mcp, audit=audit, approvals=FakeApprovals(ApprovalOutcome.CANCELLED))
    async def notify(event): events.append(event)
    result = await manager.execute_agent_tool(conversation_id="conv-1", tool=FakeTool(), arguments={"a": 1}, notify=notify)
    assert result["ok"] is False
    assert result["cancelled"] is True
    assert result.get("rejected") is not True
    assert mcp.calls == 0
    assert len(audit.updates) == 1
    assert audit.updates[0][0] == "cancelled"
    assert audit.updates[0][1]["approval_decision"] == "cancelled"

@pytest.mark.asyncio
@pytest.mark.parametrize("approval_result", [ApprovalOutcome.EXPIRED, None])
async def test_expired_approval_never_reaches_mcp_server(approval_result):
    audit, mcp = FakeAudit(), FakeMCP()
    events = []
    manager = ExecutionManager(mcp, audit=audit, approvals=FakeApprovals(approval_result))
    async def notify(event): events.append(event)
    result = await manager.execute_agent_tool(conversation_id="conv-1", tool=FakeTool(), arguments={"a": 1}, notify=notify)
    assert result["ok"] is False
    assert mcp.calls == 0
    assert len(audit.updates) == 1
    assert audit.updates[0][0] == "timed_out"
    assert audit.updates[0][1]["approval_decision"] == "expired"
    assert any(e["type"] == "approval_expired" for e in events)

@pytest.mark.asyncio
@pytest.mark.parametrize("approval_result", [ApprovalOutcome.APPROVED, True])
async def test_approved_tool_executes_and_is_audited(approval_result):
    audit, mcp = FakeAudit(), FakeMCP()
    manager = ExecutionManager(mcp, audit=audit, approvals=FakeApprovals(approval_result))
    async def notify(_): pass
    result = await manager.execute_agent_tool(conversation_id="conv-1", tool=FakeTool(), arguments={"a": 1}, notify=notify)
    assert result["ok"] is True
    assert mcp.calls == 1
    assert [status for status, _ in audit.updates] == ["approved", "running", "success"]

@pytest.mark.asyncio
async def test_cancellation_during_pending_approval_finalizes_audit_and_reraises(tmp_path):
    db_file = tmp_path / "pending_cancel.db"
    async with aiosqlite.connect(db_file) as db:
        await db.executescript(SCHEMA_SQL)
        await db.commit()

    audit = ActivityRepository(db_file)
    approvals = ApprovalManager(timeout_seconds=10)
    mcp = FakeMCP()
    manager = ExecutionManager(mcp, audit=audit, approvals=approvals)
    notified = asyncio.Event()

    async def notify(event):
        if event["type"] == "approval_required":
            notified.set()

    task = asyncio.create_task(
        manager.execute_agent_tool(
            conversation_id="conv-pending-cancel",
            tool=FakeTool(),
            arguments={"a": 1},
            notify=notify,
            approval_scope="scope-1",
        )
    )
    await notified.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert mcp.calls == 0
    rows = await audit.list(conversation_id="conv-pending-cancel")
    assert len(rows) == 1
    assert rows[0]["status"] == "cancelled"
    assert rows[0]["approval_decision"] == "cancelled"
    assert rows[0]["completed_at"] is not None

@pytest.mark.asyncio
async def test_cancellation_during_active_mcp_execution_finalizes_audit_and_reraises(tmp_path):
    db_file = tmp_path / "active_cancel.db"
    async with aiosqlite.connect(db_file) as db:
        await db.executescript(SCHEMA_SQL)
        await db.commit()

    audit = ActivityRepository(db_file)
    approvals = ApprovalManager(timeout_seconds=10)
    entered_mcp = asyncio.Event()
    release_mcp = asyncio.Event()

    class SlowMCP:
        async def call_tool(self, **kwargs):
            entered_mcp.set()
            await release_mcp.wait()
            return {"is_error": False, "text": "done"}

    manager = ExecutionManager(SlowMCP(), audit=audit, approvals=approvals, timeout_seconds=10)
    exec_id_holder = []

    async def notify(event):
        if event["type"] == "approval_required":
            exec_id_holder.append(event["execution_id"])

    task = asyncio.create_task(
        manager.execute_agent_tool(
            conversation_id="conv-active-cancel",
            tool=FakeTool(),
            arguments={"a": 1},
            notify=notify,
            approval_scope="scope-1",
        )
    )
    while not exec_id_holder:
        await asyncio.sleep(0.01)
    assert await approvals.resolve(exec_id_holder[0], True, scope="scope-1") is True
    await entered_mcp.wait()

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    rows = await audit.list(conversation_id="conv-active-cancel")
    assert len(rows) == 1
    assert rows[0]["status"] == "cancelled"
    assert rows[0]["approval_decision"] == "approved"
    assert rows[0]["completed_at"] is not None
    assert rows[0]["duration_ms"] is not None

@pytest.mark.asyncio
async def test_execution_manager_prevents_duplicate_terminal_audit_on_late_cancel():
    finalizing = asyncio.Event()
    allow_finish = asyncio.Event()

    class BlockingAudit(FakeAudit):
        async def update(self, execution_id, status, **kwargs):
            await super().update(execution_id, status, **kwargs)
            if status == "success":
                finalizing.set()
                await allow_finish.wait()

    audit, mcp = BlockingAudit(), FakeMCP()
    manager = ExecutionManager(mcp, audit=audit, approvals=FakeApprovals(ApprovalOutcome.APPROVED))
    async def notify(_): pass

    task = asyncio.create_task(
        manager.execute_agent_tool(conversation_id="conv-1", tool=FakeTool(), arguments={"a": 1}, notify=notify)
    )
    await finalizing.wait()
    task.cancel()
    await asyncio.sleep(0)
    allow_finish.set()

    with pytest.raises(asyncio.CancelledError):
        await task

    # Only one terminal status ("success") was sent; cancelled did not overwrite or duplicate it.
    assert [status for status, _ in audit.updates] == ["approved", "running", "success"]

@pytest.mark.asyncio
async def test_activity_repository_completed_at_and_terminal_immutability(tmp_path):
    db_file = tmp_path / "activity_repo.db"
    async with aiosqlite.connect(db_file) as db:
        await db.executescript(SCHEMA_SQL)
        await db.commit()

    repo = ActivityRepository(db_file)
    exec_id = await repo.create(
        conversation_id="conv-repo",
        server_id="srv-1",
        server_name="Server 1",
        tool_name="calculate",
        arguments={"expression": "1+1"},
    )
    assert await repo.update(exec_id, "cancelled", approval_decision="cancelled", error="Cancelled by user") is True
    assert await repo.update(exec_id, "error", error="Should not overwrite") is False
    assert await repo.update(exec_id, "success", result={"ok": True}) is False

    rows = await repo.list(conversation_id="conv-repo")
    assert len(rows) == 1
    assert rows[0]["status"] == "cancelled"
    assert rows[0]["approval_decision"] == "cancelled"
    assert rows[0]["error_message"] == "Cancelled by user"
    assert rows[0]["completed_at"] is not None
