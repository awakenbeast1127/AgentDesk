"""WebSocket chat endpoint with concurrent approval-message handling."""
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
                await websocket.send_json({"type": "error", "error": "Invalid JSON message."})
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
                cursor = await db.execute("SELECT id, title FROM conversations WHERE id = ?", (conversation_id,))
                conv_row = await cursor.fetchone()
                if not conv_row:
                    title = user_text[:30] + ("..." if len(user_text) > 30 else "")
                    await db.execute("INSERT INTO conversations (id, title) VALUES (?, ?)", (conversation_id, title))
                elif conv_row["title"] == "New Chat":
                    title = user_text[:30] + ("..." if len(user_text) > 30 else "")
                    await db.execute("UPDATE conversations SET title = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (title, conversation_id))
                else:
                    await db.execute("UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (conversation_id,))
                await db.execute("INSERT INTO messages (id, conversation_id, role, content) VALUES (?, ?, ?, ?)", (user_msg_id, conversation_id, "user", user_text))
                await db.commit()
                history_cursor = await db.execute("SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY created_at ASC", (conversation_id,))
                history_rows = await history_cursor.fetchall()
                history_messages = [{"role": row["role"], "content": row["content"]} for row in history_rows]

            await websocket.send_json({"type": "start", "message_id": assistant_msg_id, "user_message_id": user_msg_id})
            full_response = ""
            try:
                async def notify_approval(event):
                    await websocket.send_json(event)

                orchestrator = AgentOrchestrator(conversation_id=conversation_id, approval_notify=notify_approval, approval_scope=connection_scope)
                async for event in orchestrator.stream_turn(history_messages):
                    event_type = event.get("type")
                    if event_type == "token":
                        content = event.get("content", "")
                        full_response += content
                        await websocket.send_json({"type": "chunk", "message_id": assistant_msg_id, "content": content})
                    elif event_type in {"tool_start", "tool_result"}:
                        await websocket.send_json({**event, "message_id": assistant_msg_id})

                async with aiosqlite.connect(settings.DB_PATH) as db:
                    await db.execute("INSERT INTO messages (id, conversation_id, role, content) VALUES (?, ?, ?, ?)", (assistant_msg_id, conversation_id, "assistant", full_response))
                    await db.execute("UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (conversation_id,))
                    await db.commit()
                await websocket.send_json({"type": "done", "message_id": assistant_msg_id, "content": full_response})
            except WebSocketDisconnect:
                raise
            except Exception:
                logger.exception("Agent turn failed for conversation %s", conversation_id)
                await websocket.send_json({"type": "error", "message_id": assistant_msg_id, "error": "The agent could not complete this request. Check the backend logs."})
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected for conversation %s", conversation_id)
    finally:
        await approval_manager.cancel_scope(connection_scope)
        receiver.cancel()
        try:
            await receiver
        except asyncio.CancelledError:
            pass
