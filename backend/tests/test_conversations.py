import pytest
import os
import aiosqlite
from backend.app.config import settings, BASE_DIR
from backend.app.db.database import init_db

@pytest.mark.asyncio
async def test_database_init_and_conversation_flow():
    # Use temporary test database
    test_db = BASE_DIR / "test_agentdesk.db"
    settings.DB_PATH = test_db
    if test_db.exists():
        test_db.unlink()

    await init_db()
    assert test_db.exists()

    async with aiosqlite.connect(test_db) as db:
        db.row_factory = aiosqlite.Row
        # Create conversation
        await db.execute(
            "INSERT INTO conversations (id, title) VALUES (?, ?)",
            ("conv-1", "Test Conversation")
        )
        await db.commit()

        # Add messages
        await db.execute(
            "INSERT INTO messages (id, conversation_id, role, content) VALUES (?, ?, ?, ?)",
            ("msg-1", "conv-1", "user", "Hello agent")
        )
        await db.execute(
            "INSERT INTO messages (id, conversation_id, role, content) VALUES (?, ?, ?, ?)",
            ("msg-2", "conv-1", "assistant", "Hello! How can I help?")
        )
        await db.commit()

        # Query back
        cursor = await db.execute("SELECT * FROM conversations WHERE id = ?", ("conv-1",))
        conv = await cursor.fetchone()
        assert conv is not None
        assert conv["title"] == "Test Conversation"

        cursor = await db.execute("SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC", ("conv-1",))
        msgs = await cursor.fetchall()
        assert len(msgs) == 2
        assert msgs[0]["role"] == "user"
        assert msgs[1]["role"] == "assistant"

    # Cleanup
    if test_db.exists():
        test_db.unlink()
