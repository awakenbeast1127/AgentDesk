"""Policy-controlled MCP execution and audit lifecycle.

All agent-originated MCP calls pass through this manager. It binds execution
identity to the originating server, requires approval before dispatch, and
writes every terminal outcome to the audit repository.
"""
from __future__ import annotations

import asyncio
import time
from typing import Any, Awaitable, Callable

from ..activity.repository import ActivityRepository, activity_repository
from ..approvals.manager import ApprovalManager, ApprovalOutcome, approval_manager


def _normalize_approval_outcome(raw: Any) -> ApprovalOutcome:
    """Normalize ApprovalOutcome or legacy boolean/None test doubles."""
    if isinstance(raw, ApprovalOutcome):
        return raw
    if raw is None:
        return ApprovalOutcome.EXPIRED
    if isinstance(raw, bool):
        return ApprovalOutcome.APPROVED if raw else ApprovalOutcome.REJECTED
    if isinstance(raw, str):
        try:
            return ApprovalOutcome(raw.lower())
        except ValueError as exc:
            raise ValueError(f"Unsupported approval outcome: {raw!r}") from exc
    raise TypeError(f"Unsupported approval outcome: {raw!r}")


class ExecutionManager:
    def __init__(
        self,
        mcp_manager,
        audit: ActivityRepository = activity_repository,
        approvals: ApprovalManager = approval_manager,
        timeout_seconds: float = 30.0,
    ):
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be greater than zero")
        self.mcp_manager = mcp_manager
        self.audit = audit
        self.approvals = approvals
        self.timeout_seconds = timeout_seconds

    async def record_unavailable(self, *, conversation_id: str, tool, arguments: dict[str, Any], error: str) -> dict[str, Any]:
        """Persist a preflight failure without creating an approval or dispatching a tool."""
        execution_id = await self.audit.create(
            conversation_id=conversation_id,
            server_id=tool.server_id,
            server_name=tool.server_name,
            tool_name=tool.name,
            arguments=arguments,
        )
        await self.audit.update(
            execution_id,
            "error",
            approval_decision="not_required_server_unavailable",
            error=error,
        )
        return {
            "ok": False,
            "execution_id": execution_id,
            "server_id": tool.server_id,
            "server_name": tool.server_name,
            "tool_name": tool.name,
            "failure_class": "server_unavailable",
            "error": error,
        }

    async def execute_agent_tool(
        self,
        *,
        conversation_id: str,
        tool,
        arguments: dict[str, Any],
        notify: Callable[[dict[str, Any]], Awaitable[None]],
        approval_scope: str = "default",
    ) -> dict[str, Any]:
        """Approve, execute on the owning server, and audit one tool call."""
        if not isinstance(arguments, dict):
            raise ValueError("Tool arguments must be a JSON object")
        if not getattr(tool, "server_id", None) or not getattr(tool, "name", None):
            raise ValueError("Tool identity must include server_id and tool name")

        execution_id = await self.audit.create(
            conversation_id=conversation_id,
            server_id=tool.server_id,
            server_name=tool.server_name,
            tool_name=tool.name,
            arguments=arguments,
        )
        base = {
            "execution_id": execution_id,
            "server_id": tool.server_id,
            "server_name": tool.server_name,
            "tool_name": tool.name,
            "arguments": arguments,
        }

        terminal_status: str | None = None
        approved_granted = False
        execution_started: float | None = None

        async def _finalize_audit(
            status: str,
            *,
            approval_decision: str | None = None,
            result: Any = None,
            error: str | None = None,
            duration_ms: int | None = None,
        ) -> bool:
            nonlocal terminal_status
            if terminal_status is not None:
                return False
            terminal_status = status
            task = asyncio.ensure_future(
                self.audit.update(
                    execution_id,
                    status,
                    approval_decision=approval_decision,
                    result=result,
                    error=error,
                    duration_ms=duration_ms,
                )
            )
            pending_cancel: asyncio.CancelledError | None = None
            while not task.done():
                try:
                    await asyncio.shield(task)
                except asyncio.CancelledError as exc:
                    pending_cancel = exc
            if pending_cancel is not None:
                raise pending_cancel
            return True

        try:
            try:
                raw_outcome = await self.approvals.request(
                    execution_id=execution_id,
                    payload=base,
                    notify=notify,
                    scope=approval_scope,
                )
                outcome = _normalize_approval_outcome(raw_outcome)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                message = f"Approval could not be completed: {type(exc).__name__}"
                await _finalize_audit(
                    "error",
                    approval_decision="unavailable",
                    error=message,
                )
                return {
                    "ok": False, "execution_id": execution_id,
                    "server_id": tool.server_id, "tool_name": tool.name,
                    "error": message,
                }

            if outcome == ApprovalOutcome.EXPIRED:
                message = "The approval request expired. The tool was not executed."
                await _finalize_audit(
                    "timed_out",
                    approval_decision="expired",
                    error=message,
                )
                try:
                    await notify({"type": "approval_expired", "execution_id": execution_id})
                except Exception:
                    pass
                return {
                    "ok": False, "rejected": True, "expired": True,
                    "outcome": outcome.value,
                    "execution_id": execution_id,
                    "server_id": tool.server_id, "tool_name": tool.name,
                    "error": message,
                }

            if outcome == ApprovalOutcome.CANCELLED:
                message = "The approval request was cancelled. The tool was not executed."
                await _finalize_audit(
                    "cancelled",
                    approval_decision="cancelled",
                    error=message,
                )
                try:
                    await notify({"type": "approval_cancelled", "execution_id": execution_id})
                except Exception:
                    pass
                return {
                    "ok": False, "cancelled": True,
                    "outcome": outcome.value,
                    "execution_id": execution_id,
                    "server_id": tool.server_id, "tool_name": tool.name,
                    "error": message,
                }

            if outcome == ApprovalOutcome.REJECTED:
                message = "The user rejected this tool call. The tool was not executed."
                await _finalize_audit(
                    "rejected",
                    approval_decision="rejected",
                    error=message,
                )
                return {
                    "ok": False, "rejected": True,
                    "outcome": outcome.value,
                    "execution_id": execution_id,
                    "server_id": tool.server_id, "tool_name": tool.name,
                    "error": message,
                }

            if outcome != ApprovalOutcome.APPROVED:
                raise RuntimeError(f"Unexpected approval outcome: {outcome!r}")

            approved_granted = True
            await self.audit.update(
                execution_id, "approved", approval_decision="approved"
            )
            await self.audit.update(execution_id, "running")

            execution_started = time.perf_counter()
            try:
                result = await asyncio.wait_for(
                    self.mcp_manager.call_tool(
                        server_id_or_name=tool.server_id,
                        tool_name=tool.name,
                        arguments=arguments,
                        timeout=self.timeout_seconds,
                    ),
                    timeout=self.timeout_seconds + 2,
                )
                duration_ms = int((time.perf_counter() - execution_started) * 1000)

                # The MCP manager returns the actual owner ID. Refuse to report a
                # successful result if a future routing implementation violates it.
                actual_server_id = result.get("server_id") if isinstance(result, dict) else None
                if actual_server_id and actual_server_id != tool.server_id:
                    raise RuntimeError(
                        "MCP routing identity mismatch; result came from an unexpected server"
                    )

                is_error = bool(result.get("is_error")) if isinstance(result, dict) else True
                text = str(result.get("text", ""))[:20000] if isinstance(result, dict) else str(result)[:20000]
                payload = {
                    "ok": not is_error,
                    "execution_id": execution_id,
                    "server_id": tool.server_id,
                    "server_name": tool.server_name,
                    "tool_name": tool.name,
                    "result": (
                        result.get("structured_content")
                        if result.get("structured_content") is not None
                        else result.get("content", text)
                    ) if isinstance(result, dict) else text,
                    "text": text,
                }
                await _finalize_audit(
                    "error" if is_error else "success",
                    result=payload,
                    error=text if is_error else None,
                    duration_ms=duration_ms,
                )
                return payload

            except (asyncio.TimeoutError, TimeoutError):
                duration_ms = int((time.perf_counter() - execution_started) * 1000)
                message = f"Tool execution exceeded the {self.timeout_seconds:g}-second timeout."
                await _finalize_audit(
                    "timed_out",
                    error=message,
                    duration_ms=duration_ms,
                )
                return {
                    "ok": False, "execution_id": execution_id,
                    "server_id": tool.server_id, "tool_name": tool.name,
                    "error": message,
                }
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                duration_ms = int((time.perf_counter() - execution_started) * 1000)
                message = str(exc)[:2000]
                await _finalize_audit(
                    "error",
                    error=message,
                    duration_ms=duration_ms,
                )
                return {
                    "ok": False, "execution_id": execution_id,
                    "server_id": tool.server_id, "tool_name": tool.name,
                    "error": message,
                }
        except asyncio.CancelledError:
            duration_ms = (
                int((time.perf_counter() - execution_started) * 1000)
                if execution_started is not None
                else None
            )
            cancel_message = (
                "Tool execution was cancelled before completion."
                if approved_granted
                else "The approval request was cancelled. The tool was not executed."
            )
            await _finalize_audit(
                "cancelled",
                approval_decision="approved" if approved_granted else "cancelled",
                error=cancel_message,
                duration_ms=duration_ms,
            )
            raise
