"""End-to-end WebSocket + MultiAgentOrchestrator + Approval + STDIO MCP tests."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.activity.repository import activity_repository
from backend.app.agents.runtime import runtime
from backend.app.config import settings
from backend.app.main import app


class ScriptedGeminiProvider:
    """Deterministic LLM stand-in driving real AgentOrchestrator/MCP/Approval."""

    def __init__(self, *args, **kwargs):
        self.api_key = "scripted-test-key"

    async def generate_text(self, messages, system_instruction=None, **kwargs):
        sys_text = system_instruction or ""
        if "task planner" in sys_text.lower():
            return (
                '{"steps": ['
                '{"title": "Execute calculation", "description": "Use MCP calculate", "depends_on": []},'
                '{"title": "Synthesize response", "description": "Report result", "depends_on": [1]}'
                "]}"
            )
        content = str(messages[-1].get("content", "")) if messages else ""
        if "specialist results:" in content.lower():
            return "Verified calculation result from specialist execution."
        return "Analysis completed."

    async def stream_text(self, messages, system_instruction=None, **kwargs):
        yield "Direct response."

    async def generate_with_tools(
        self,
        messages,
        tool_declarations,
        state=None,
        function_responses=None,
        system_instruction=None,
    ):
        sys_text = system_instruction or ""
        if function_responses is None:
            if "Research Agent" in sys_text:
                echo_decl = next(
                    item for item in tool_declarations
                    if item["name"].endswith("_echo")
                )
                return {
                    "text": "",
                    "function_calls": [{
                        "name": echo_decl["name"],
                        "args": {"message": "research-context"},
                    }],
                    "state": ["research-tool-call"],
                }
            calc_decl = next(
                item for item in tool_declarations
                if item["name"].endswith("_calculate")
            )
            return {
                "text": "",
                "function_calls": [{
                    "name": calc_decl["name"],
                    "args": {"expression": "42 * 97"},
                }],
                "state": ["execution-tool-call"],
            }

        resp = function_responses[0]["response"]
        if resp.get("ok"):
            return {
                "text": f"Tool result is {resp.get('text')}.",
                "function_calls": [],
                "state": ["tool-done-turn"],
            }
        return {
            "text": f"Tool execution was not approved: {resp.get('error')}",
            "function_calls": [],
            "state": ["tool-rejected-turn"],
        }


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    db_file = tmp_path / "m8_integration.db"
    monkeypatch.setattr(settings, "DB_PATH", db_file)
    monkeypatch.setattr(runtime, "db_path", db_file)
    monkeypatch.setattr(activity_repository, "db_path", db_file)
    monkeypatch.setattr(
        "backend.app.llm.gemini_provider.GeminiProvider",
        ScriptedGeminiProvider,
    )

    monkeypatch.setattr(
        "backend.app.agents.orchestrator.GeminiProvider",
        ScriptedGeminiProvider,
    )

    yield


def _run_ws_turn(client: TestClient, conv_id: str, prompt: str, decision: str):
    events = []
    with client.websocket_connect(f"/ws/chat/{conv_id}") as websocket:
        websocket.send_json({"type": "user_message", "content": prompt})
        while True:
            msg = websocket.receive_json()
            events.append(msg)
            if msg["type"] == "approval_required":
                websocket.send_json({
                    "type": "approval_response",
                    "execution_id": msg["execution_id"],
                    "decision": decision,
                })
            elif msg["type"] in {"done", "error"}:
                break
    return events


def test_m8_ws_multi_agent_approve_executes_real_mcp_and_audits():
    with TestClient(app) as client:
        conv_id = client.post("/api/conversations", json={"title": "M8 Approve Test"}).json()["id"]
        events = _run_ws_turn(
            client,
            conv_id,
            "Research and calculate 42 * 97 using the tool, then analyze it",
            decision="approve",
        )

        event_types = [e["type"] for e in events]
        assert event_types[0] == "start"
        assert "task_plan" in event_types
        assert "agent_start" in event_types
        assert "tool_start" in event_types
        assert "approval_required" in event_types
        assert "tool_result" in event_types
        assert "agent_complete" in event_types
        assert event_types[-1] == "done"

        tool_results = [e for e in events if e["type"] == "tool_result"]
        assert len(tool_results) == 2
        assert all(item["success"] is True for item in tool_results)
        assert [item["tool_name"] for item in tool_results] == ["echo", "calculate"]
        assert "research-context" in tool_results[0]["content"]
        assert "4074" in tool_results[1]["content"]
        assert all(item["server_id"] == "default-stdio-test" for item in tool_results)

        activity = client.get(f"/api/activity?conversation_id={conv_id}").json()
        assert activity["count"] == 2
        assert {row["tool_name"] for row in activity["items"]} == {"echo", "calculate"}
        assert all(row["server_id"] == "default-stdio-test" for row in activity["items"])
        assert all(row["status"] == "success" for row in activity["items"])
        assert all(row["approval_decision"] == "approved" for row in activity["items"])
        assert all(row["completed_at"] is not None for row in activity["items"])


def test_m8_ws_multi_agent_reject_blocks_mcp_dispatch_and_audits():
    with TestClient(app) as client:
        conv_id = client.post("/api/conversations", json={"title": "M8 Reject Test"}).json()["id"]
        events = _run_ws_turn(
            client,
            conv_id,
            "Calculate 42 * 97",
            decision="reject",
        )

        assert any(e["type"] == "approval_required" for e in events)
        tool_results = [e for e in events if e["type"] == "tool_result"]
        assert len(tool_results) == 1
        assert tool_results[0]["success"] is False
        assert "rejected" in tool_results[0]["content"].lower()

        activity = client.get(f"/api/activity?conversation_id={conv_id}").json()
        assert activity["count"] == 1
        record = activity["items"][0]
        assert record["status"] == "rejected"
        assert record["approval_decision"] == "rejected"
        assert record["completed_at"] is not None


def test_m8_ws_multi_agent_cancel_during_approval_blocks_mcp_and_audits():
    with TestClient(app) as client:
        conv_id = client.post("/api/conversations", json={"title": "M8 Cancel Test"}).json()["id"]
        events = []
        with client.websocket_connect(f"/ws/chat/{conv_id}") as websocket:
            websocket.send_json({
                "type": "user_message",
                "content": "Research and calculate 42 * 97 using the tool, then analyze it",
            })
            sent_cancel = False
            while True:
                msg = websocket.receive_json()
                events.append(msg)
                if msg["type"] == "approval_required" and not sent_cancel:
                    sent_cancel = True
                    websocket.send_json({"type": "cancel_turn"})
                elif msg["type"] in {"done", "error"}:
                    break

        assert sent_cancel
        assert not any(e["type"] == "tool_result" for e in events)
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
        assert record["approval_decision"] == "cancelled"
        assert record["completed_at"] is not None
