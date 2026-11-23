import uuid
import json
import logging
import aiosqlite
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from ..config import settings
from ..llm.gemini_provider import GeminiProvider

logger = logging.getLogger("agentdesk.ws")
router = APIRouter(tags=["websocket"])

@router.websocket("/ws/chat/{conversation_id}")
async def websocket_chat(websocket: WebSocket, conversation_id: str):
    await websocket.accept()
    logger.info(f"WebSocket client connected for conversation: {conversation_id}")
    
    try:
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)
            action = payload.get("type")

            if action == "user_message":
                user_text = payload.get("content", "").strip()
                if not user_text:
                    continue

                user_msg_id = str(uuid.uuid4())
                assistant_msg_id = str(uuid.uuid4())

                # Persist user message and retrieve history
                async with aiosqlite.connect(settings.DB_PATH) as db:
                    db.row_factory = aiosqlite.Row
                    # Ensure conversation exists
                    cursor = await db.execute(
                        "SELECT id, title FROM conversations WHERE id = ?",
                        (conversation_id,)
                    )
                    conv_row = await cursor.fetchone()
                    if not conv_row:
                        title = user_text[:30] + ("..." if len(user_text) > 30 else "")
                        await db.execute(
                            "INSERT INTO conversations (id, title) VALUES (?, ?)",
                            (conversation_id, title)
                        )
                    else:
                        if conv_row["title"] == "New Chat":
                            new_title = user_text[:30] + ("..." if len(user_text) > 30 else "")
                            await db.execute(
                                "UPDATE conversations SET title = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                                (new_title, conversation_id)
                            )
                        else:
                            await db.execute(
                                "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                                (conversation_id,)
                            )

                    await db.execute(
                        "INSERT INTO messages (id, conversation_id, role, content) VALUES (?, ?, ?, ?)",
                        (user_msg_id, conversation_id, "user", user_text)
                    )
                    await db.commit()

                    # Fetch all messages for context
                    history_cursor = await db.execute(
                        "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                        (conversation_id,)
                    )
                    history_rows = await history_cursor.fetchall()
                    history_messages = [
                        {"role": r["role"], "content": r["content"]}
                        for r in history_rows
                    ]

                # Notify client that assistant started generating
                await websocket.send_json({
                    "type": "start",
                    "message_id": assistant_msg_id,
                    "user_message_id": user_msg_id
                })

                provider = GeminiProvider()
                full_response = ""

                try:
                    async for token in provider.stream_text(history_messages):
                        full_response += token
                        await websocket.send_json({
                            "type": "chunk",
                            "message_id": assistant_msg_id,
                            "content": token
                        })

                    # Persist assistant response in DB
                    async with aiosqlite.connect(settings.DB_PATH) as db:
                        await db.execute(
                            "INSERT INTO messages (id, conversation_id, role, content) VALUES (?, ?, ?, ?)",
                            (assistant_msg_id, conversation_id, "assistant", full_response)
                        )
                        await db.execute(
                            "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                            (conversation_id,)
                        )
                        await db.commit()

                    await websocket.send_json({
                        "type": "done",
                        "message_id": assistant_msg_id,
                        "content": full_response
                    })

                except Exception as stream_err:
                    logger.error(f"Error streaming response: {stream_err}", exc_info=True)
                    await websocket.send_json({
                        "type": "error",
                        "message_id": assistant_msg_id,
                        "error": str(stream_err)
                    })

    except WebSocketDisconnect:
        logger.info(f"WebSocket client disconnected for conversation: {conversation_id}")
    except Exception as e:
        logger.error(f"Unexpected WebSocket error: {e}", exc_info=True)
