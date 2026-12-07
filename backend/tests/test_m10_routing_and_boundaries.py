"""M10 tests: intelligent routing, capability boundaries, context continuity, and cancellation."""
from __future__ import annotations

import asyncio
import threading
import pytest
from fastapi.testclient import TestClient

from backend.app.activity.repository import activity_repository
from backend.app.agents.multi_agent import MultiAgentOrchestrator
from backend.app.agents.router import route_request
from backend.app.agents.runtime import runtime
from backend.app.config import settings
from backend.app.main import app
from backend.app.mcp.manager import mcp_manager
from backend.app.mcp.models import MCPTool


class RecordingStreamingProvider:
    def __init__(self, *args, **kwargs):
        self.api_key = "test-key"
        self.generate_calls = []
        self.stream_calls = []
        self.tool_calls = []

    async def generate_text(self, messages, system_instruction=None, **kwargs):
        self.generate_calls.append({"messages": messages, "system_instruction": system_instruction})
        if "task planner" in (system_instruction or "").lower():
            return '{"steps":[{"title":"Step 1","description":"Do work","depends_on":[]}]}'
        return "Analysis summary using prior context."

    async def stream_text(self, messages, system_instruction=None, **kwargs):
        self.stream_calls.append({"messages": messages, "system_instruction": system_instruction})
        for token in ["Streamed ", "answer."]:
            yield token

    async def generate_with_tools(
        self,
        messages,
        tool_declarations,
        state=None,
        function_responses=None,
        system_instruction=None,
    ):
        self.tool_calls.append({
            "tool_names": [d["name"] for d in tool_declarations],
            "system_instruction": system_instruction,
        })
        latest_user = ""
        for item in reversed(messages or []):
            if item.get("role") == "user":
                latest_user = str(item.get("content", "")).lower()
                break
        wants_tool = any(
            kw in latest_user
            for kw in ("calculate", "compute", "research", "execute", "cleanup", "tool")
        )
        if function_responses is None and tool_declarations and wants_tool:
            calc_decl = next(
                (d for d in tool_declarations if d["name"].endswith("_calculate")),
                tool_declarations[0],
            )
            return {
                "text": "",
                "function_calls": [{"name": calc_decl["name"], "args": {"expression": "2 + 2"}}],
                "state": ["tool-turn"],
            }
        if not wants_tool:
            return {"text": "Streamed answer.", "function_calls": [], "state": ["direct-turn"]}
        return {"text": "Specialist completed.", "function_calls": [], "state": ["done-turn"]}


class DualToolManager:
    def __init__(self):
        self.tools = [
            MCPTool(
                name="read_docs",
                description="Read docs",
                input_schema={"type": "object", "properties": {}},
                server_name="Public Server",
                server_id="pub-1",
                is_sensitive=False,
            ),
            MCPTool(
                name="delete_prod",
                description="Delete records",
                input_schema={"type": "object", "properties": {}},
                server_name="Admin Server",
                server_id="adm-1",
                is_sensitive=True,
            ),
        ]
        self.called = []

    def get_all_tools(self):
        return list(self.tools)

    def is_connected(self, server_id):
        return True

    async def call_tool(self, server_id_or_name, tool_name, arguments=None, timeout=30.0):
        self.called.append((server_id_or_name, tool_name))
        return {"server_id": server_id_or_name, "is_error": False, "text": f"ok:{tool_name}"}


class ApproveAudit:
    async def create(self, **kwargs):
        return "exec-m10"

    async def update(self, *args, **kwargs):
        pass


class AlwaysApprove:
    async def request(self, **kwargs):
        return True


def test_request_router_decisions():
    simple = route_request("Explain how Model Context Protocol works.")
    assert simple.mode == "single"

    single_tool = route_request("Calculate 42 * 97")
    assert single_tool.mode == "single"

    research = route_request("Research the latest MCP SDK features")
    assert research.mode == "multi"
    assert "research" in research.specialist_roles

    compare = route_request("Compare STDIO and Streamable HTTP trade-offs")
    assert compare.mode == "multi"
    assert "analysis" in compare.specialist_roles

    multi_step = route_request("Research AI pricing, calculate monthly cost, and compare vendors")
    assert multi_step.mode == "multi"
    assert multi_step.specialist_roles == ("research", "execution", "analysis")


@pytest.mark.asyncio
async def test_research_capability_boundary_and_context_continuity():
    provider = RecordingStreamingProvider()
    manager = DualToolManager()

    from backend.app.agents.orchestrator import AgentOrchestrator
    from backend.app.execution.manager import ExecutionManager

    exec_mgr = ExecutionManager(manager, audit=ApproveAudit(), approvals=AlwaysApprove())

    def factory(**kwargs):
        return AgentOrchestrator(execution_manager=exec_mgr, **kwargs)

    orchestrator = MultiAgentOrchestrator(
        provider=provider,
        manager=manager,
        max_agents=3,
        executor_factory=factory,
    )

    async def notify(_event):
        return None

    history = [
        {"role": "user", "content": "We are evaluating Server A vs Server B."},
        {"role": "assistant", "content": "Got it, Server A is faster."},
        {"role": "user", "content": "Research docs, execute cleanup, and compare risks"},
    ]

    events = [
        event
        async for event in orchestrator.stream_turn(
            history,
            system_instruction="Memory: Prefer concise bullet points.",
            conversation_id="conv-m10",
            approval_notify=notify,
        )
    ]

    # Research specialist only saw non-sensitive pub-1_read_docs; Execution saw both.
    assert provider.tool_calls[0]["tool_names"] == ["pub_1_read_docs"]
    assert provider.tool_calls[2]["tool_names"] == ["pub_1_read_docs", "adm_1_delete_prod"]

    # Analysis received prior conversation history and memory instruction.
    assert len(provider.generate_calls) == 1
    assert any("Server A" in m["content"] for m in provider.generate_calls[0]["messages"])
    assert "Prefer concise bullet points" in (provider.generate_calls[0]["system_instruction"] or "")

    # Supervisor streamed synthesis with history and memory instruction.
    assert len(provider.stream_calls) == 1
    assert any("Server A" in m["content"] for m in provider.stream_calls[0]["messages"])
    assert "Prefer concise bullet points" in (provider.stream_calls[0]["system_instruction"] or "")

    # Emitted agent_update and agent-attributed tool events.
    assert any(e.get("type") == "agent_update" for e in events)
    tool_starts = [e for e in events if e.get("type") == "tool_start"]
    assert tool_starts[0]["agent"] == "research"
    assert tool_starts[1]["agent"] == "execution"
    assert "".join(e["content"] for e in events if e.get("type") == "token") == "Streamed answer."


def test_ws_routing_single_vs_multi_and_cancel_turn(tmp_path, monkeypatch):
    db_file = tmp_path / "m10_ws.db"
    monkeypatch.setattr(settings, "DB_PATH", db_file)
    monkeypatch.setattr(runtime, "db_path", db_file)
    monkeypatch.setattr(activity_repository, "db_path", db_file)
    monkeypatch.setattr("backend.app.llm.gemini_provider.GeminiProvider", RecordingStreamingProvider)
    monkeypatch.setattr(
        "backend.app.agents.orchestrator.GeminiProvider",
        RecordingStreamingProvider,
    )

    with TestClient(app) as client:
        conv_id = client.post("/api/conversations", json={"title": "M10 WS"}).json()["id"]
        with client.websocket_connect(f"/ws/chat/{conv_id}") as ws:
            # 1. Single-agent conversational turn should stream directly without multi-agent overhead
            ws.send_json({"type": "user_message", "content": "Hello, explain MCP briefly."})
            events = []
            while True:
                msg = ws.receive_json()
                events.append(msg)
                if msg["type"] in {"done", "error"}:
                    break
            routing = next(e for e in events if e["type"] == "routing")
            assert routing["mode"] == "single"
            assert not any(e["type"] == "agent_start" for e in events)
            assert any(e["type"] == "chunk" for e in events)

            # 2. Turn cancelled while awaiting tool approval
            ws.send_json({"type": "user_message", "content": "Calculate 9 * 9"})
            saw_approval = False
            cancel_events = []
            while True:
                msg = ws.receive_json()
                cancel_events.append(msg)
                if msg["type"] == "approval_required" and not saw_approval:
                    saw_approval = True
                    ws.send_json({"type": "cancel_turn"})
                elif msg["type"] in {"done", "error"}:
                    break
            assert saw_approval
            assert not any(e["type"] == "tool_result" for e in cancel_events)
            assert any(
                e["type"] == "notice" and "turn cancelled" in e["message"].lower()
                for e in cancel_events
            )
            assert not any(
                e["type"] == "notice" and "no active turn" in e["message"].lower()
                for e in cancel_events
            )

        activity = client.get(f"/api/activity?conversation_id={conv_id}").json()
        assert activity["count"] == 1
        assert activity["items"][0]["status"] == "cancelled"
        assert activity["items"][0]["approval_decision"] == "cancelled"
        assert activity["items"][0]["completed_at"] is not None


def test_ws_cancel_during_active_mcp_execution(tmp_path, monkeypatch):
    db_file = tmp_path / "m10_active_cancel.db"
    monkeypatch.setattr(settings, "DB_PATH", db_file)
    monkeypatch.setattr(runtime, "db_path", db_file)
    monkeypatch.setattr(activity_repository, "db_path", db_file)
    monkeypatch.setattr("backend.app.llm.gemini_provider.GeminiProvider", RecordingStreamingProvider)
    monkeypatch.setattr(
        "backend.app.agents.orchestrator.GeminiProvider",
        RecordingStreamingProvider,
    )

    entered = threading.Event()
    release = asyncio.Event()

    async def slow_call_tool(server_id_or_name, tool_name, arguments=None, timeout=30.0):
        entered.set()
        await release.wait()
        return {"server_id": server_id_or_name, "is_error": False, "text": "4"}

    with TestClient(app) as client:
        monkeypatch.setattr(mcp_manager, "call_tool", slow_call_tool)
        conv_id = client.post("/api/conversations", json={"title": "M10 Active Cancel"}).json()["id"]
        with client.websocket_connect(f"/ws/chat/{conv_id}") as ws:
            ws.send_json({"type": "user_message", "content": "Calculate 2 + 2"})
            events = []
            while True:
                msg = ws.receive_json()
                events.append(msg)
                if msg["type"] == "approval_required":
                    ws.send_json({
                        "type": "approval_response",
                        "execution_id": msg["execution_id"],
                        "decision": "approve",
                    })
                    assert entered.wait(timeout=5)
                    ws.send_json({"type": "cancel_turn"})
                elif msg["type"] in {"done", "error"}:
                    break

            assert any(
                e["type"] == "notice" and "turn cancelled" in e["message"].lower()
                for e in events
            )
            assert not any(
                e["type"] == "notice" and "no active turn" in e["message"].lower()
                for e in events
            )

        activity = client.get(f"/api/activity?conversation_id={conv_id}").json()
        assert activity["count"] == 1
        record = activity["items"][0]
        assert record["status"] == "cancelled"
        assert record["approval_decision"] == "approved"
        assert record["completed_at"] is not None


def test_ws_connection_approval_and_cancellation_isolation(tmp_path, monkeypatch):
    db_file = tmp_path / "m10_isolation.db"
    monkeypatch.setattr(settings, "DB_PATH", db_file)
    monkeypatch.setattr(runtime, "db_path", db_file)
    monkeypatch.setattr(activity_repository, "db_path", db_file)
    monkeypatch.setattr("backend.app.llm.gemini_provider.GeminiProvider", RecordingStreamingProvider)
    monkeypatch.setattr(
        "backend.app.agents.orchestrator.GeminiProvider",
        RecordingStreamingProvider,
    )

    with TestClient(app) as client:
        conv1 = client.post("/api/conversations", json={"title": "Conn 1"}).json()["id"]
        conv2 = client.post("/api/conversations", json={"title": "Conn 2"}).json()["id"]

        with client.websocket_connect(f"/ws/chat/{conv1}") as ws1, client.websocket_connect(f"/ws/chat/{conv2}") as ws2:
            ws1.send_json({"type": "user_message", "content": "Calculate 2 + 2"})
            ws2.send_json({"type": "user_message", "content": "Calculate 2 + 2"})

            exec1 = None
            while exec1 is None:
                msg = ws1.receive_json()
                if msg["type"] == "approval_required":
                    exec1 = msg["execution_id"]

            exec2 = None
            while exec2 is None:
                msg = ws2.receive_json()
                if msg["type"] == "approval_required":
                    exec2 = msg["execution_id"]

            # Connection 1 must NOT be allowed to resolve Connection 2's approval
            ws1.send_json({
                "type": "approval_response",
                "execution_id": exec2,
                "decision": "approve",
            })
            notice_msg = ws1.receive_json()
            assert notice_msg["type"] == "notice"
            assert "no longer active" in notice_msg["message"].lower()

            # Cancelling Connection 1 must NOT affect Connection 2's pending execution
            ws1.send_json({"type": "cancel_turn"})
            ws1_events = []
            while True:
                msg = ws1.receive_json()
                ws1_events.append(msg)
                if msg["type"] in {"done", "error"}:
                    break
            assert any(
                e["type"] == "notice" and "turn cancelled" in e["message"].lower()
                for e in ws1_events
            )

            # Connection 2 can still approve and complete its own execution
            ws2.send_json({
                "type": "approval_response",
                "execution_id": exec2,
                "decision": "approve",
            })
            ws2_events = []
            while True:
                msg = ws2.receive_json()
                ws2_events.append(msg)
                if msg["type"] in {"done", "error"}:
                    break
            assert any(e["type"] == "tool_result" and e.get("success") is True for e in ws2_events)

        act1 = client.get(f"/api/activity?conversation_id={conv1}").json()
        act2 = client.get(f"/api/activity?conversation_id={conv2}").json()
        assert act1["count"] == 1
        assert act1["items"][0]["status"] == "cancelled"
        assert act1["items"][0]["approval_decision"] == "cancelled"
        assert act1["items"][0]["completed_at"] is not None
        assert act2["count"] == 1
        assert act2["items"][0]["status"] == "success"
        assert act2["items"][0]["approval_decision"] == "approved"
        assert act2["items"][0]["completed_at"] is not None
