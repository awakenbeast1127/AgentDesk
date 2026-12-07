"""WebSocket chat endpoint with intelligent routing, tool events, cancellation, and approvals."""
from __future__ import annotations

import asyncio
import json
import logging
import uuid

import aiosqlite
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..agents.multi_agent import MultiAgentOrchestrator
from ..agents.orchestrator import AgentOrchestrator
from ..agents.router import route_request
from ..agents.runtime import runtime
from ..approvals.manager import approval_manager
from ..config import settings

logger = logging.getLogger("agentdesk.ws")
router = APIRouter(tags=["websocket"])


def _friendly_agent_error(exc: Exception) -> dict[str, object]:
    """Translate common Gemini/provider failures into safe UI-facing messages."""
    message = str(exc)
    normalized = message.lower()
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    response = getattr(exc, "response", None)
    status = status or getattr(response, "status_code", None)
    status_text = str(status or "")

    if status_text == "503" or "503 unavailable" in normalized or "high demand" in normalized or "service unavailable" in normalized:
        return {
            "code": "GEMINI_UNAVAILABLE",
            "retryable": True,
            "error": "Gemini is temporarily experiencing high demand (503). Wait a little and retry your message.",
        }
    if status_text == "429" or "resource_exhausted" in normalized or "rate limit" in normalized or "429" in normalized:
        return {
            "code": "GEMINI_RATE_LIMITED",
            "retryable": True,
            "error": "Gemini rate limit reached. Wait briefly before sending another request.",
        }
    if status_text in {"401", "403"} or "api key not valid" in normalized or "unauthorized" in normalized:
        return {
            "code": "GEMINI_AUTH_ERROR",
            "retryable": False,
            "error": "Gemini rejected the API credentials. Check the API key in AgentDesk Settings.",
        }
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)) or "timed out" in normalized or "timeout" in normalized:
        return {
            "code": "PROVIDER_TIMEOUT",
            "retryable": True,
            "error": "The model request timed out. Please retry.",
        }
    return {
        "code": "AGENT_REQUEST_FAILED",
        "retryable": False,
        "error": "The agent could not complete this request. Check the backend logs for details.",
    }


@router.websocket("/ws/chat/{conversation_id}")
async def websocket_chat(websocket: WebSocket, conversation_id: str):
    await websocket.accept()
    logger.info("WebSocket connected for conversation %s", conversation_id)
    inbound: asyncio.Queue = asyncio.Queue()
    send_lock = asyncio.Lock()
    connection_scope = str(uuid.uuid4())
    active_turn_task: asyncio.Task | None = None

    async def send_event(event: dict) -> None:
        async with send_lock:
            await websocket.send_json(event)

    async def run_turn(user_text: str) -> None:
        user_msg_id = str(uuid.uuid4())
        assistant_msg_id = str(uuid.uuid4())
        decision = route_request(user_text)
        logger.info(
            "Routing turn conversation=%s mode=%s reason=%s specialists=%s",
            conversation_id,
            decision.mode,
            decision.reason,
            list(decision.specialist_roles),
        )

        async with aiosqlite.connect(settings.DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT id, title FROM conversations WHERE id = ?", (conversation_id,)
            )
            conv_row = await cursor.fetchone()
            if not conv_row:
                title = user_text[:30] + ("..." if len(user_text) > 30 else "")
                await db.execute(
                    "INSERT INTO conversations (id, title) VALUES (?, ?)",
                    (conversation_id, title),
                )
            elif conv_row["title"] == "New Chat":
                title = user_text[:30] + ("..." if len(user_text) > 30 else "")
                await db.execute(
                    "UPDATE conversations SET title = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (title, conversation_id),
                )
            else:
                await db.execute(
                    "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (conversation_id,),
                )

            await db.execute(
                "INSERT INTO messages (id, conversation_id, role, content) VALUES (?, ?, ?, ?)",
                (user_msg_id, conversation_id, "user", user_text),
            )
            await db.commit()

        history_messages, conversation_summary = await runtime.prepare_context(conversation_id)
        memory_instruction = await runtime.memory_instruction()

        plan = None
        plan_instruction = ""
        if decision.mode == "multi":
            plan = await runtime.create_plan(conversation_id, user_text)
            await runtime.update_step(plan["id"], 1, "in_progress")
            plan_instruction = (
                "Task plan (work toward this goal; use MCP tools only through the existing approval flow): "
                + json.dumps([
                    {
                        "step": step["step_number"],
                        "title": step["title"],
                        "description": step["description"],
                    }
                    for step in plan["steps"]
                ])
            )

        system_instruction = "\n\n".join(
            part for part in [
                memory_instruction,
                ("Prior conversation summary: \n" + conversation_summary) if conversation_summary else "",
                plan_instruction,
                "Context policy: prioritize the latest user request and relevant recent history. "
                "Do not claim a tool action succeeded unless its execution result confirms it.",
            ]
            if part
        )

        # Start the assistant turn before publishing routing/planning/agent events.
        await send_event({
            "type": "start",
            "message_id": assistant_msg_id,
            "user_message_id": user_msg_id,
        })
        await send_event({
            "type": "routing",
            "message_id": assistant_msg_id,
            "mode": decision.mode,
            "reason": decision.reason,
            "specialists": list(decision.specialist_roles),
        })
        if plan is not None:
            await send_event({"type": "task_plan", "plan": plan})

        full_response = ""
        turn_failed = False

        try:
            async def notify_approval(event):
                await send_event(event)

            if decision.mode == "multi":
                orchestrator = MultiAgentOrchestrator(max_agents=3)
                stream = orchestrator.stream_turn(
                    history_messages,
                    system_instruction=system_instruction,
                    conversation_id=conversation_id,
                    approval_notify=notify_approval,
                    approval_scope=connection_scope,
                )
            else:
                orchestrator = AgentOrchestrator(
                    conversation_id=conversation_id,
                    approval_notify=notify_approval,
                    approval_scope=connection_scope,
                )
                stream = orchestrator.stream_turn(
                    history_messages,
                    system_instruction=system_instruction,
                )

            async with asyncio.timeout(180):
                async for event in stream:
                    event_type = event.get("type")
                    if event_type in {"agent_start", "agent_update", "agent_complete"}:
                        if event_type == "agent_complete" and event.get("status") == "failed":
                            turn_failed = True
                        await send_event({**event, "message_id": assistant_msg_id})
                    elif event_type == "token":
                        content = event.get("content", "")
                        full_response += content
                        await send_event({
                            "type": "chunk",
                            "message_id": assistant_msg_id,
                            "content": content,
                        })
                    elif event_type == "tool_result":
                        if not event.get("success", False):
                            turn_failed = True
                        await send_event({**event, "message_id": assistant_msg_id})
                    elif event_type == "tool_start":
                        await send_event({**event, "message_id": assistant_msg_id})

            async with aiosqlite.connect(settings.DB_PATH) as db:
                await db.execute(
                    "INSERT INTO messages (id, conversation_id, role, content) VALUES (?, ?, ?, ?)",
                    (assistant_msg_id, conversation_id, "assistant", full_response),
                )
                await db.execute(
                    "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (conversation_id,),
                )
                await db.commit()

            if plan is not None:
                for step in plan["steps"]:
                    await runtime.update_step(
                        plan["id"],
                        step["step_number"],
                        "failed" if turn_failed else "completed",
                        result="One or more tool executions failed." if turn_failed else "Task turn completed successfully.",
                        error="A required tool execution did not succeed." if turn_failed else None,
                    )
                completed_plan = await runtime.get_plan(plan["id"])
                await send_event({"type": "task_plan", "plan": completed_plan})

            await send_event({
                "type": "done",
                "message_id": assistant_msg_id,
                "content": full_response,
            })
        except asyncio.CancelledError:
            logger.info("Turn cancelled for conversation %s", conversation_id)
            if plan is not None:
                try:
                    for step in plan["steps"]:
                        await runtime.update_step(
                            plan["id"],
                            step["step_number"],
                            "skipped",
                            result="Cancelled by user.",
                        )
                    cancelled_plan = await runtime.get_plan(plan["id"])
                    await send_event({"type": "task_plan", "plan": cancelled_plan})
                except Exception:
                    logger.exception("Could not update cancelled plan")
            cancelled_text = full_response or "Response cancelled."
            try:
                async with aiosqlite.connect(settings.DB_PATH) as db:
                    await db.execute(
                        "INSERT INTO messages (id, conversation_id, role, content) VALUES (?, ?, ?, ?)",
                        (assistant_msg_id, conversation_id, "assistant", cancelled_text),
                    )
                    await db.commit()
                await send_event({"type": "notice", "message": "Turn cancelled by user."})
                await send_event({
                    "type": "done",
                    "message_id": assistant_msg_id,
                    "content": cancelled_text,
                })
            except Exception:
                pass
        except WebSocketDisconnect:
            raise
        except Exception as exc:
            logger.exception("Agent turn failed for conversation %s", conversation_id)
            if plan is not None:
                try:
                    await runtime.update_step(plan["id"], 1, "failed", error=str(exc)[:1000])
                    failed_plan = await runtime.get_plan(plan["id"])
                    await send_event({"type": "task_plan", "plan": failed_plan})
                except Exception:
                    logger.exception("Could not persist failed task plan")
            error_payload = _friendly_agent_error(exc)
            await send_event({
                "type": "error",
                "message_id": assistant_msg_id,
                **error_payload,
            })

    async def receive_loop():
        try:
            while True:
                raw = await websocket.receive_text()
                try:
                    payload = json.loads(raw)
                except json.JSONDecodeError:
                    await inbound.put({"type": "invalid"})
                    continue
                if not isinstance(payload, dict):
                    await inbound.put({"type": "invalid"})
                    continue

                msg_type = payload.get("type")
                if msg_type == "approval_response":
                    execution_id = str(payload.get("execution_id") or "")
                    approved = payload.get("decision") == "approve"
                    resolved = await approval_manager.resolve(
                        execution_id, approved, scope=connection_scope
                    )
                    if not resolved:
                        await inbound.put({"type": "notice", "message": "That approval request is no longer active."})
                elif msg_type == "cancel_turn":
                    await inbound.put({"type": "cancel_turn"})
                else:
                    await inbound.put(payload)
        except WebSocketDisconnect:
            await inbound.put({"type": "disconnect"})
        except Exception:
            logger.exception("WebSocket receive loop failed")
            await inbound.put({"type": "disconnect"})

    receiver = asyncio.create_task(receive_loop())
    try:
        while True:
            payload = await inbound.get()
            msg_type = payload.get("type")
            if msg_type == "disconnect":
                break
            if msg_type == "invalid":
                await send_event({"type": "error", "error": "Invalid JSON message.", "code": "INVALID_MESSAGE", "retryable": False})
                continue
            if msg_type == "notice":
                await send_event({"type": "notice", "message": payload["message"]})
                continue
            if msg_type == "cancel_turn":
                if active_turn_task is not None and not active_turn_task.done():
                    active_turn_task.cancel()
                    await approval_manager.cancel_scope(connection_scope)
                    try:
                        await active_turn_task
                    except asyncio.CancelledError:
                        pass
                else:
                    await approval_manager.cancel_scope(connection_scope)
                    await send_event({"type": "notice", "message": "No active turn to cancel."})
                continue
            if msg_type != "user_message":
                continue

            user_text = str(payload.get("content") or "").strip()
            if not user_text:
                continue

            if active_turn_task is not None and not active_turn_task.done():
                await send_event({
                    "type": "notice",
                    "message": "An agent turn is already running. Wait for it to finish or cancel it first.",
                })
                continue

            active_turn_task = asyncio.create_task(run_turn(user_text))
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected for conversation %s", conversation_id)
    finally:
        if active_turn_task is not None and not active_turn_task.done():
            active_turn_task.cancel()
        await approval_manager.cancel_scope(connection_scope)
        if active_turn_task is not None:
            try:
                await active_turn_task
            except (asyncio.CancelledError, Exception):
                pass
        receiver.cancel()
        try:
            await receiver
        except asyncio.CancelledError:
            pass
