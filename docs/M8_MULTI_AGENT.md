# AgentDesk M8 — Multi-Agent Architecture

## What changed

M8 adds a supervisor-controlled, bounded multi-agent workflow while retaining
the existing M7 runtime and M6.4 execution security boundary.

### Agent catalog

- **Supervisor** coordinates specialist work and synthesizes the final answer.
- **Research** gathers information and can use connected MCP tools through the
  existing approval-enforced agent execution pipeline.
- **Analysis** evaluates specialist findings, assumptions, comparisons and gaps.
- **Execution** performs operational work through the same controlled pipeline.

Agent definitions and capabilities live in `backend/app/agents/multi_agent.py`.
The task router uses a bounded deterministic intent classifier. It does not
allow an LLM to invent agent names or recursively delegate without limits.

### Shared task context

`SharedTaskContext` carries the task ID, conversation ID, original request and
specialist results. It retains at most eight results and bounds prompt context.
Agent handoffs are sequential in this release; this avoids uncontrolled
parallel tool execution and makes approval ordering predictable.

### Tool safety

Research and Execution agents delegate MCP-capable work to the existing
`AgentOrchestrator`. That component routes every MCP call through
`ExecutionManager`, which owns approval, server identity, dispatch, timeout,
and audit. No new agent has direct access to MCP session methods.

### WebSocket and frontend

The WebSocket stream now includes:
- `agent_start`
- `agent_update` (reserved for incremental status updates)
- `agent_complete`

The Agent Workspace displays each specialist's current/completed/failed state.
The existing task plan, approval panel, tool cards and audit views remain in
place. The `start` event is emitted before task-plan and agent events.

## Current boundaries

- Delegation is sequential, not parallel.
- Role assignment is intent-based and bounded to three specialists per turn.
- Research quality depends on connected MCP search/retrieval tools; without
  them, the Research Agent can only use the model's existing knowledge.
- Agents do not have independent long-term memories. They receive the existing
  conversation summary and memory instruction through the shared task context.
- No agent can bypass the existing approval flow.
- Agent events are streamed live; detailed agent transcripts are not yet stored
  as separate database records. Conversation messages and tool audit remain
  persistent through the existing systems.

## Verification

Added `backend/tests/test_m8_multi_agent.py` for:
- Agent catalog and bounded shared context.
- Supervisor intent routing.
- Research → Analysis → Supervisor handoff order.

Python syntax compilation passed during package preparation. The four isolated M8
unit tests passed in the preparation environment. The full backend suite and
frontend production build must still be run in the user's Windows environment
with the project's installed dependencies.
