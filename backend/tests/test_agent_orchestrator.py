
import pytest

from backend.app.agents.orchestrator import AgentOrchestrator
from backend.app.execution.manager import ExecutionManager


class FakeTool:
    def __init__(self, name="calculate", server_name="Test Server", server_id="server-1"):
        self.name = name
        self.description = "Perform a calculation"
        self.input_schema = {
            "type": "object",
            "properties": {"expression": {"type": "string"}},
            "required": ["expression"],
        }
        self.server_name = server_name
        self.server_id = server_id


class FakeManager:
    def __init__(self):
        self.called = []

    def get_all_tools(self):
        return [FakeTool()]

    def is_connected(self, server_id):
        return True

    async def call_tool(
        self,
        server_id_or_name,
        tool_name,
        arguments,
        timeout=30.0,
    ):
        self.called.append((server_id_or_name, tool_name, arguments))
        return {
            "is_error": False,
            "text": "11250",
            "content": [{"type": "text", "text": "11250"}],
            "structured_content": {"answer": 11250},
        }


class FakeAudit:
    async def create(self, **kwargs):
        return "test-execution"

    async def update(self, *args, **kwargs):
        pass


class FakeApprovals:
    async def request(self, **kwargs):
        return True


class FakeProvider:
    async def generate_with_tools(
        self,
        messages,
        tool_declarations,
        state=None,
        function_responses=None,
        system_instruction=None,
    ):
        if function_responses is None:
            return {
                "text": "",
                "function_calls": [{
                    "name": tool_declarations[0]["name"],
                    "args": {"expression": "450 * 25"},
                }],
                "state": ["model-function-call"],
            }

        assert function_responses[0]["response"]["ok"] is True

        return {
            "text": "450 multiplied by 25 is 11,250.",
            "function_calls": [],
            "state": ["model-final"],
        }

    async def stream_text(self, messages, system_instruction=None):
        yield "No tools available."


async def fake_notify(event):
    pass


@pytest.mark.asyncio
async def test_orchestrator_executes_mcp_tool_and_returns_final_answer():
    manager = FakeManager()

    execution_manager = ExecutionManager(
        manager,
        audit=FakeAudit(),
        approvals=FakeApprovals(),
    )

    orchestrator = AgentOrchestrator(
        provider=FakeProvider(),
        manager=manager,
        execution_manager=execution_manager,
        conversation_id="test-conversation",
        approval_notify=fake_notify,
    )

    events = [
        event async for event in orchestrator.stream_turn(
            [{"role": "user", "content": "Calculate 450 times 25"}]
        )
    ]

    assert manager.called == [
        ("server-1", "calculate", {"expression": "450 * 25"})
    ]

    assert any(event["type"] == "tool_start" for event in events)

    assert any(
        event["type"] == "tool_result" and event["success"]
        for event in events
    )

    assert events[-1] == {
        "type": "token",
        "content": "450 multiplied by 25 is 11,250.",
    }


@pytest.mark.asyncio
async def test_orchestrator_uses_plain_stream_when_no_mcp_tools():
    class EmptyManager:
        def get_all_tools(self):
            return []

    orchestrator = AgentOrchestrator(
        provider=FakeProvider(),
        manager=EmptyManager(),
    )

    events = [
        event async for event in orchestrator.stream_turn(
            [{"role": "user", "content": "Hello"}]
        )
    ]

    assert events == [
        {"type": "token", "content": "No tools available."}
    ]
