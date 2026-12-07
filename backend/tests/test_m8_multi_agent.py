
from __future__ import annotations

import pytest

from backend.app.agents.multi_agent import (
    AGENTS,
    AgentResult,
    MultiAgentOrchestrator,
    SharedTaskContext,
)


class FakeProvider:
    def __init__(self):
        self.calls = []

    async def generate_text(self, messages, system_instruction=None):
        self.calls.append({
            "messages": messages,
            "system_instruction": system_instruction,
        })
        return f"provider-response-{len(self.calls)}"


class FakeExecutor:
    def __init__(
        self,
        calls,
        *,
        provider,
        manager,
        conversation_id,
        approval_notify,
        approval_scope,
        tool_filter = None,
        fail=False,

    ):
        self.calls = calls
        self.fail = fail
        self.tool_filter = tool_filter

        self.configuration = {
            "provider": provider,
            "manager": manager,
            "conversation_id": conversation_id,
            "approval_notify": approval_notify,
            "approval_scope": approval_scope,
        }

    async def stream_turn(self, messages, system_instruction=None):
        self.calls.append({
            **self.configuration,
            "system_instruction": system_instruction,
        })

        if self.fail:
            raise RuntimeError("Simulated execution failure")

        yield {
            "type": "token",
            "content": "Specialist finding",
        }

        yield {
            "type": "tool_result",
            "success": True,
            "tool_name": "calculate",
        }


def user_messages(request):
    return [{"role": "user", "content": request}]


@pytest.mark.asyncio
async def test_agent_definitions_and_task_decomposition():
    assert {"supervisor", "research", "analysis", "execution"} <= set(AGENTS)

    tasks = MultiAgentOrchestrator._build_tasks(
        "Research the latest AI market, calculate costs, and compare alternatives"
    )

    assert [task.agent for task in tasks] == [
        "research",
        "execution",
        "analysis",
    ]

    direct_execution = MultiAgentOrchestrator._build_tasks(
        "Calculate 25 multiplied by 4"
    )

    assert [task.agent for task in direct_execution] == ["execution"]


def test_shared_context_is_bounded():
    context = SharedTaskContext(
        task_id="task-1",
        conversation_id="conversation-1",
        user_request="Research and analyze",
    )

    for index in range(10):
        context.add(
            AgentResult(
                task_id=f"subtask-{index}",
                agent="research",
                status="completed",
                content=f"Finding {index}",
            )
        )

    assert len(context.results) == 8

    retained_context = context.as_prompt_context()

    assert "Finding 0" not in retained_context
    assert "Finding 1" not in retained_context
    assert "Finding 2" in retained_context
    assert "Finding 9" in retained_context


@pytest.mark.asyncio
async def test_multi_agent_delegation_and_shared_context():
    provider = FakeProvider()
    manager = object()
    approval_notify = object()
    executor_calls = []

    def executor_factory(**kwargs):
        return FakeExecutor(executor_calls, **kwargs)

    orchestrator = MultiAgentOrchestrator(
        provider=provider,
        manager=manager,
        max_agents=3,
        executor_factory=executor_factory,
    )

    events = []

    async for event in orchestrator.stream_turn(
        user_messages(
            "Research the latest AI market, calculate costs, and compare alternatives"
        ),
        conversation_id="conversation-123",
        approval_notify=approval_notify,
        approval_scope="test-scope",
    ):
        events.append(event)

    # Research and Execution use the existing tool-aware executor.
    assert len(executor_calls) == 2

    # Both delegated executions receive the central manager and approval context.
    for call in executor_calls:
        assert call["manager"] is manager
        assert call["approval_notify"] is approval_notify
        assert call["conversation_id"] == "conversation-123"
        assert call["approval_scope"] == "test-scope"

    # The second specialist receives findings from the first.
    assert "[research / completed]" in executor_calls[1]["system_instruction"]

    # Tool activity is forwarded to the outer runtime.
    assert len([
        event for event in events
        if event.get("type") == "tool_result"
    ]) == 2

    # Analysis and final synthesis use the provider.
    assert len(provider.calls) == 2

    assert any(
        event.get("agent") == "supervisor"
        and event.get("status") == "completed"
        for event in events
    )

    assert events[-1]["type"] == "agent_complete"
    assert events[-1]["agent"] == "supervisor"


@pytest.mark.asyncio
async def test_direct_execution_uses_controlled_executor():
    provider = FakeProvider()
    manager = object()
    executor_calls = []

    def executor_factory(**kwargs):
        return FakeExecutor(executor_calls, **kwargs)

    orchestrator = MultiAgentOrchestrator(
        provider=provider,
        manager=manager,
        executor_factory=executor_factory,
    )

    events = []

    async for event in orchestrator.stream_turn(
        user_messages("Calculate 100 divided by 4"),
        conversation_id="execution-test",
    ):
        events.append(event)

    assert len(executor_calls) == 1
    assert executor_calls[0]["manager"] is manager

    assert any(
        event.get("type") == "agent_complete"
        and event.get("agent") == "execution"
        and event.get("status") == "completed"
        for event in events
    )


@pytest.mark.asyncio
async def test_agent_failure_stops_delegation_and_propagates():
    provider = FakeProvider()
    executor_calls = []

    def failing_executor_factory(**kwargs):
        return FakeExecutor(
            executor_calls,
            fail=True,
            **kwargs,
        )

    orchestrator = MultiAgentOrchestrator(
        provider=provider,
        executor_factory=failing_executor_factory,
    )

    events = []

    with pytest.raises(RuntimeError, match="Simulated execution failure"):
        async for event in orchestrator.stream_turn(
            user_messages("Research the latest AI market"),
            conversation_id="failure-test",
        ):
            events.append(event)

    assert len(executor_calls) == 1

    assert any(
        event.get("agent") == "research"
        and event.get("status") == "failed"
        for event in events
    )

    assert any(
        event.get("agent") == "supervisor"
        and event.get("status") == "failed"
        for event in events
    )

    # Failed delegation must not continue into synthesis.
    assert len(provider.calls) == 0
