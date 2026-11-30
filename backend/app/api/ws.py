"""WebSocket chat endpoint with agent tool events and approval handling."""
from __future__ import annotations

import asyncio
import json
import logging
import uuid

import aiosqlite
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..agents.orchestrator import AgentOrchestrator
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
    connection_scope = str(uuid.uuid4())

    async def receive_loop():
        try:
            while True:
                raw = await websocket.receive_text()
                try:
                    payload = json.loads(raw)
                except json.JSONDecodeError:
                    await inbound.put({"type": "invalid"})
                    continue

                if payload.get("type") == "approval_response":
                    execution_id = str(payload.get("execution_id") or "")
                    approved = payload.get("decision") == "approve"
                    resolved = await approval_manager.resolve(execution_id, approved)
                    if not resolved:
                        await inbound.put({"type": "notice", "message": "That approval request is no longer active."})
                else:
                    await inbound.put(payload)
        except WebSocketDisconnect:
            await approval_manager.cancel_scope(connection_scope)
            await inbound.put({"type": "disconnect"})
        except Exception:
            logger.exception("WebSocket receive loop failed")
            await approval_manager.cancel_scope(connection_scope)
            await inbound.put({"type": "disconnect"})

    receiver = asyncio.create_task(receive_loop())
    try:
        while True:
            payload = await inbound.get()
            if payload.get("type") == "disconnect":
                break
            if payload.get("type") == "invalid":
                await websocket.send_json({"type": "error", "error": "Invalid JSON message.", "code": "INVALID_MESSAGE", "retryable": False})
                continue
            if payload.get("type") == "notice":
                await websocket.send_json({"type": "notice", "message": payload["message"]})
                continue
            if payload.get("type") != "user_message":
                continue

            user_text = str(payload.get("content") or "").strip()
            if not user_text:
                continue

            user_msg_id = str(uuid.uuid4())
            assistant_msg_id = str(uuid.uuid4())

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
                history_cursor = await db.execute(
                    "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                    (conversation_id,),
                )
                history_rows = await history_cursor.fetchall()
                history_messages = [
                    {"role": row["role"], "content": row["content"]}
                    for row in history_rows
                ]

            await websocket.send_json({
                "type": "start",
                "message_id": assistant_msg_id,
                "user_message_id": user_msg_id,
            })
            full_response = ""
            try:
                async def notify_approval(event):
                    await websocket.send_json(event)

                orchestrator = AgentOrchestrator(
                    conversation_id=conversation_id,
                    approval_notify=notify_approval,
                    approval_scope=connection_scope,
                )
                async for event in orchestrator.stream_turn(history_messages):
                    event_type = event.get("type")
                    if event_type == "token":
                        content = event.get("content", "")
                        full_response += content
                        await websocket.send_json({
                            "type": "chunk",
                            "message_id": assistant_msg_id,
                            "content": content,
                        })
                    elif event_type in {"tool_start", "tool_result"}:
                        await websocket.send_json({**event, "message_id": assistant_msg_id})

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

                await websocket.send_json({
                    "type": "done",
                    "message_id": assistant_msg_id,
                    "content": full_response,
                })
            except WebSocketDisconnect:
                raise
            except Exception as exc:
                logger.exception("Agent turn failed for conversation %s", conversation_id)
                error_payload = _friendly_agent_error(exc)
                await websocket.send_json({
                    "type": "error",
                    "message_id": assistant_msg_id,
                    **error_payload,
                })
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected for conversation %s", conversation_id)
    finally:
        await approval_manager.cancel_scope(connection_scope)
        receiver.cancel()
        try:
            await receiver
        except asyncio.CancelledError:
            pass
