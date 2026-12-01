"""Bounded multi-agent orchestration for AgentDesk M8.

Specialist agents produce text findings; the Execution Agent delegates MCP work
to the existing AgentOrchestrator, which in turn uses ExecutionManager for every
approval, dispatch and audit operation. No specialist can call MCP directly.
"""
from __future__ import annotations

import inspect
import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, AsyncIterator



@dataclass(frozen=True)
class AgentDefinition:
    name: str
    role: str
    capabilities: tuple[str, ...]


AGENTS = {
    "supervisor": AgentDefinition(
        "Supervisor", "Coordinates the task, delegates work and synthesizes results.",
        ("task_decomposition", "delegation", "result_synthesis"),
    ),
    "research": AgentDefinition(
        "Research", "Collects relevant information and identifies evidence and gaps.",
        ("information_gathering", "source_analysis", "evidence_extraction"),
    ),
    "analysis": AgentDefinition(
        "Analysis", "Evaluates findings, assumptions, risks and trade-offs.",
        ("reasoning", "comparison", "validation"),
    ),
    "execution": AgentDefinition(
        "Execution", "Performs operational work through AgentDesk's controlled runtime.",
        ("approved_mcp_execution", "bounded_recovery", "result_reporting"),
    ),
}


@dataclass
class AgentTask:
    task_id: str
    agent: str
    objective: str
    status: str = "pending"


@dataclass
class AgentResult:
    task_id: str
    agent: str
    status: str
    content: str
    error: str | None = None


@dataclass
class SharedTaskContext:
    task_id: str
    conversation_id: str
    user_request: str
    results: list[AgentResult] = field(default_factory=list)

    def add(self, result: AgentResult) -> None:
        self.results.append(result)
        # Bound shared context so agent handoffs cannot grow without limit.
        self.results[:] = self.results[-8:]

    def as_prompt_context(self) -> str:
        return "\n\n".join(
            f"[{item.agent} / {item.status}]\n{item.content[:8000]}"
            for item in self.results
        )[-24000:]


class MultiAgentOrchestrator:
    """Supervisor-controlled, sequential multi-agent workflow with bounded handoffs."""

    def __init__(self, provider=None, manager=None, max_agents: int = 3, executor_factory=None):
        if provider is None:
            from ..llm.gemini_provider import GeminiProvider
            provider = GeminiProvider()
        self.provider = provider
        self.manager = manager
        self.executor_factory = executor_factory
        self.max_agents = max(1, min(max_agents, 4))

    @staticmethod
    def _build_tasks(request: str) -> list[AgentTask]:
        text = request.lower()
        research = bool(re.search(
            r"\b(research|search|find|look up|latest|current|investigate|gather)\b", text
        ))
        execution = bool(re.search(
            r"\b(calculate|compute|execute|run|use the tool|call the tool|fetch|"
            r"query the database|create|build|write|draft|generate|make)\b", text
        ))
        analysis = bool(re.search(
            r"\b(analy[sz]e|compare|evaluate|assess|review|recommend|decide|"
            r"pros and cons|trade.?offs)\b", text
        ))
        roles: list[str] = []
        if research:
            roles.append("research")
        if execution:
            roles.append("execution")
        if analysis or research or not execution:
            roles.append("analysis")
        # A direct execution request is handled by the existing tool-aware runtime.
        if not roles:
            roles.append("analysis")
        roles = roles[:3]
        return [
            AgentTask(str(uuid.uuid4()), role, f"{AGENTS[role].role} User request: {request}")
            for role in roles[:3]
        ][:3]

    async def stream_turn(
        self,
        messages: list[dict[str, str]],
        *,
        system_instruction: str | None = None,
        conversation_id: str = "",
        approval_notify=None,
        approval_scope: str = "default",
    ) -> AsyncIterator[dict[str, Any]]:
        request = next(
            (str(item.get("content", "")) for item in reversed(messages)
             if item.get("role") == "user"), ""
        )
        task_id = str(uuid.uuid4())
        context = SharedTaskContext(task_id, conversation_id, request)
        tasks = self._build_tasks(request)[:self.max_agents]

        yield {
            "type": "agent_start", "task_id": task_id, "agent": "supervisor",
            "agent_name": AGENTS["supervisor"].name,
            "message": f"Coordinating {len(tasks)} specialist task(s).",
        }

        for task in tasks:
            task.status = "running"
            definition = AGENTS[task.agent]
            yield {
                "type": "agent_start", "task_id": task_id, "agent": task.agent,
                "agent_name": definition.name, "agent_task_id": task.task_id,
                "message": task.objective,
            }
            try:
                if task.agent in {"research", "execution"}:
                    # Research and Execution may use MCP tools, but only through
                    # the existing approval-enforced AgentOrchestrator pipeline.
                    executor_factory = self.executor_factory
                    if executor_factory is None:
                        from .orchestrator import AgentOrchestrator
                        executor_factory = AgentOrchestrator
                    executor_kwargs: dict[str, Any] = {
                        "provider": self.provider,
                        "manager": self.manager,
                        "conversation_id": conversation_id,
                        "approval_notify": approval_notify,
                        "approval_scope": approval_scope,
                    }
                    try:
                        params = inspect.signature(executor_factory).parameters
                        accepts_filter = (
                            "tool_filter" in params
                            or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
                        )
                    except (TypeError, ValueError):
                        accepts_filter = False
                    if accepts_filter and task.agent == "research":
                        # Research specialist is bounded to non-sensitive tools only.
                        executor_kwargs["tool_filter"] = lambda tool: not bool(getattr(tool, "is_sensitive", False))

                    executor = executor_factory(**executor_kwargs)
                    chunks: list[str] = []
                    prior_context = context.as_prompt_context()
                    boundary_note = (
                        "Capability boundary: you may only invoke non-sensitive read/discovery MCP tools. "
                        if task.agent == "research" else ""
                    )
                    role_instruction = (
                        f"You are the AgentDesk {definition.name} Agent. "
                        f"{definition.role} Focus only on this responsibility. "
                        + boundary_note
                        + (f"Shared findings from previous agents:\n{prior_context}\n\n" if prior_context else "")
                        + "Use connected MCP tools when they are relevant; every tool "
                        "call must go through AgentDesk's approval flow. "
                        "Report tool results accurately."
                    )
                    combined_instruction = "\n\n".join(
                        item for item in [system_instruction, role_instruction] if item
                    )
                    async for event in executor.stream_turn(
                        messages, system_instruction=combined_instruction
                    ):
                        if event.get("type") == "token":
                            chunks.append(str(event.get("content", "")))
                        else:
                            if event.get("type") == "tool_start":
                                yield {
                                    "type": "agent_update",
                                    "task_id": task_id,
                                    "agent": task.agent,
                                    "agent_name": definition.name,
                                    "agent_task_id": task.task_id,
                                    "status": "running",
                                    "message": f"Invoking {event.get('tool_name', 'tool')} on {event.get('server_name', 'MCP server')}.",
                                }
                            # Keep specialist drafts internal; expose tool activity with agent attribution.
                            yield {
                                **event,
                                "agent": task.agent,
                                "agent_name": definition.name,
                            }
                    content = "".join(chunks)
                else:
                    prior = context.as_prompt_context()
                    prompt = (
                        f"User request:\n{request}\n\n"
                        f"Shared task context:\n{prior or 'No prior agent findings.'}\n\n"
                        "Return concise, factual findings. Distinguish evidence from assumptions. "
                        "Do not claim external actions or tool executions."
                    )
                    analysis_history = [
                        {"role": str(m.get("role", "user")), "content": str(m.get("content", ""))[:4000]}
                        for m in messages[-8:]
                        if m.get("content")
                    ]
                    if not analysis_history or analysis_history[-1].get("content") != prompt:
                        analysis_history.append({"role": "user", "content": prompt})
                    analysis_instruction = "\n\n".join(
                        item for item in [
                            system_instruction,
                            (
                                f"You are the AgentDesk {definition.name} Agent. "
                                f"Your responsibility: {definition.role} "
                                "Stay within your role and return a useful structured result."
                            ),
                        ]
                        if item
                    )
                    content = await self.provider.generate_text(
                        analysis_history,
                        system_instruction=analysis_instruction,
                    )
                result = AgentResult(task.task_id, task.agent, "completed", content[:12000])
                task.status = "completed"
                context.add(result)
                yield {
                    "type": "agent_complete", "task_id": task_id,
                    "agent": task.agent, "agent_name": definition.name,
                    "agent_task_id": task.task_id, "status": "completed",
                    "message": "Specialist task completed.",
                }
            except Exception as exc:
                task.status = "failed"
                context.add(AgentResult(task.task_id, task.agent, "failed", "", str(exc)[:1000]))
                yield {
                    "type": "agent_complete", "task_id": task_id,
                    "agent": task.agent, "agent_name": definition.name,
                    "agent_task_id": task.task_id, "status": "failed",
                    "message": str(exc)[:500],
                }
                yield {
                    "type": "agent_complete", "task_id": task_id,
                    "agent": "supervisor", "agent_name": AGENTS["supervisor"].name,
                    "status": "failed", "message": "A delegated agent failed; orchestration stopped.",
                }
                raise

        if not context.results:
            yield {"type": "token", "content": "I couldn't complete the request because no agent produced a result."}
        else:
            yield {
                "type": "agent_update",
                "task_id": task_id,
                "agent": "supervisor",
                "agent_name": AGENTS["supervisor"].name,
                "status": "running",
                "message": "Synthesizing specialist findings into final response.",
            }
            synthesis_prompt = (
                f"User request:\n{request}\n\n"
                f"Specialist results:\n{context.as_prompt_context()}\n\n"
                "Synthesize a clear final answer. Preserve uncertainty and report failed work honestly. "
                "Do not claim any action succeeded unless the execution result confirms it."
            )
            synthesis_messages = [
                {"role": str(m.get("role", "user")), "content": str(m.get("content", ""))[:4000]}
                for m in messages[-8:]
                if m.get("content")
            ]
            synthesis_messages.append({"role": "user", "content": synthesis_prompt})
            synthesis_instruction = "\n\n".join(
                item for item in [
                    system_instruction,
                    (
                        "You are the AgentDesk Supervisor Agent. Combine specialist results into "
                        "one accurate, useful response. Do not invent facts or actions."
                    ),
                ]
                if item
            )
            try:
                emitted_any = False
                if hasattr(self.provider, "stream_text"):
                    async for chunk in self.provider.stream_text(
                        synthesis_messages,
                        system_instruction=synthesis_instruction,
                    ):
                        if chunk:
                            emitted_any = True
                            yield {"type": "token", "content": chunk}
                else:
                    final = await self.provider.generate_text(
                        synthesis_messages,
                        system_instruction=synthesis_instruction,
                    )
                    if final:
                        emitted_any = True
                        yield {"type": "token", "content": final}
                if not emitted_any:
                    yield {"type": "token", "content": "The agents completed without a final response."}
            except Exception as exc:
                yield {
                    "type": "agent_complete", "task_id": task_id,
                    "agent": "supervisor", "agent_name": AGENTS["supervisor"].name,
                    "status": "failed", "message": str(exc)[:500],
                }
                raise
        yield {
            "type": "agent_complete", "task_id": task_id, "agent": "supervisor",
            "agent_name": AGENTS["supervisor"].name, "status": "completed",
            "message": "All delegated work has been reviewed.",
        }
