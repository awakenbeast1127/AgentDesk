"""Policy-controlled MCP execution and audit lifecycle."""
import asyncio
import time
from typing import Any, Awaitable, Callable
from ..activity.repository import ActivityRepository, activity_repository
from ..approvals.manager import ApprovalManager, approval_manager

class ExecutionManager:
    def __init__(self, mcp_manager, audit: ActivityRepository = activity_repository, approvals: ApprovalManager = approval_manager, timeout_seconds: float = 30.0):
        self.mcp_manager = mcp_manager
        self.audit = audit
        self.approvals = approvals
        self.timeout_seconds = timeout_seconds

    async def execute_agent_tool(self, *, conversation_id: str, tool, arguments: dict[str, Any], notify: Callable[[dict[str, Any]], Awaitable[None]], approval_scope: str = "default"):
        execution_id = await self.audit.create(conversation_id=conversation_id, server_id=tool.server_id, server_name=tool.server_name, tool_name=tool.name, arguments=arguments)
        base = {"execution_id": execution_id, "server_id": tool.server_id, "server_name": tool.server_name, "tool_name": tool.name, "arguments": arguments}
        approved = await self.approvals.request(execution_id=execution_id, payload=base, notify=notify, scope=approval_scope)
        if approved is None:
            await notify({"type": "approval_expired", "execution_id": execution_id})
            await self.audit.update(execution_id, "timed_out", approval_decision="expired", error="Approval request expired. The tool was not executed.")
            return {"ok": False, "rejected": True, "execution_id": execution_id, "error": "The approval request expired. The tool was not executed."}
        if not approved:
            await self.audit.update(execution_id, "rejected", approval_decision="rejected", error="The user rejected this tool call. The tool was not executed.")
            return {"ok": False, "rejected": True, "execution_id": execution_id, "error": "The user rejected this tool call. The tool was not executed."}

        await self.audit.update(execution_id, "approved", approval_decision="approved")
        await self.audit.update(execution_id, "running")
        started = time.perf_counter()
        try:
            result = await asyncio.wait_for(
                self.mcp_manager.call_tool(server_id_or_name=tool.server_id, tool_name=tool.name, arguments=arguments, timeout=self.timeout_seconds),
                timeout=self.timeout_seconds + 2,
            )
            duration_ms = int((time.perf_counter() - started) * 1000)
            is_error = bool(result.get("is_error"))
            payload = {"ok": not is_error, "execution_id": execution_id, "tool_name": tool.name, "server_name": tool.server_name, "result": result.get("structured_content") if result.get("structured_content") is not None else result.get("content", result.get("text", "")), "text": str(result.get("text", ""))[:20000]}
            await self.audit.update(execution_id, "error" if is_error else "success", result=payload, error=payload.get("text") if is_error else None, duration_ms=duration_ms)
            return payload
        except asyncio.TimeoutError:
            duration_ms = int((time.perf_counter() - started) * 1000)
            message = f"Tool execution exceeded the {self.timeout_seconds:g}-second timeout."
            await self.audit.update(execution_id, "timed_out", error=message, duration_ms=duration_ms)
            return {"ok": False, "execution_id": execution_id, "error": message}
        except Exception as exc:
            duration_ms = int((time.perf_counter() - started) * 1000)
            await self.audit.update(execution_id, "error", error=str(exc)[:2000], duration_ms=duration_ms)
            return {"ok": False, "execution_id": execution_id, "error": str(exc)[:2000]}
