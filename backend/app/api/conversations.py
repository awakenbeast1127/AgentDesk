import uuid
from typing import List
from fastapi import APIRouter, HTTPException, Depends
import aiosqlite
from ..db.database import get_db
from ..db.models import ConversationCreate, ConversationResponse, MessageResponse

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("", response_model=List[ConversationResponse])
async def list_conversations(db: aiosqlite.Connection = Depends(get_db)):
    cursor = await db.execute(
        "SELECT id, title, created_at, updated_at FROM conversations ORDER BY updated_at DESC"
    )
    rows = await cursor.fetchall()
    return [
        ConversationResponse(
            id=row["id"],
            title=row["title"],
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"])
        )
        for row in rows
    ]


@router.post("", response_model=ConversationResponse)
async def create_conversation(
        conv: ConversationCreate,
        db: aiosqlite.Connection = Depends(get_db)
):
    conv_id = str(uuid.uuid4())
    await db.execute(
        "INSERT INTO conversations (id, title) VALUES (?, ?)",
        (conv_id, conv.title or "New Chat")
    )
    await db.commit()

    cursor = await db.execute(
        "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
        (conv_id,)
    )
    row = await cursor.fetchone()
    return ConversationResponse(
        id=row["id"],
        title=row["title"],
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
        messages=[]
    )


@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
        conversation_id: str,
        db: aiosqlite.Connection = Depends(get_db)
):
    cursor = await db.execute(
        "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
        (conversation_id,)
    )
    row = await cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msg_cursor = await db.execute(
        "SELECT id, conversation_id, role, content, tool_calls_json, tool_call_id, created_at "
        "FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
        (conversation_id,)
    )
    msg_rows = await msg_cursor.fetchall()
    messages = [
        MessageResponse(
            id=m["id"],
            conversation_id=m["conversation_id"],
            role=m["role"],
            content=m["content"],
            tool_calls_json=m["tool_calls_json"],
            tool_call_id=m["tool_call_id"],
            created_at=str(m["created_at"])
        )
        for m in msg_rows
    ]

    return ConversationResponse(
        id=row["id"],
        title=row["title"],
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
        messages=messages
    )


@router.delete("/{conversation_id}")
async def delete_conversation(
        conversation_id: str,
        db: aiosqlite.Connection = Depends(get_db)
):
    await db.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
    await db.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
    await db.commit()
    return {"status": "success", "deleted_id": conversation_id}
