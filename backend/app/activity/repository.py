"""SQLite persistence for tool execution audit records."""
import json
import uuid
from typing import Any, Optional
import aiosqlite
from ..config import settings

class ActivityRepository:
    def __init__(self, db_path=None):
        self.db_path = db_path or settings.DB_PATH

    async def create(self, *, conversation_id: str, server_id: str, server_name: str, tool_name: str, arguments: dict[str, Any]) -> str:
        execution_id = str(uuid.uuid4())
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO tool_executions (id, conversation_id, server_name, tool_name, arguments_json, status, server_id, approval_decision) VALUES (?, ?, ?, ?, ?, 'pending_approval', ?, 'pending')",
                (execution_id, conversation_id, server_name, tool_name, json.dumps(arguments, ensure_ascii=False, default=str), server_id),
            )
            await db.commit()
        return execution_id

    TERMINAL_STATUSES = ("rejected", "cancelled", "success", "error", "timed_out")

    async def update(self, execution_id: str, status: str, *, approval_decision: Optional[str] = None, result: Any = None, error: Optional[str] = None, duration_ms: Optional[int] = None) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                UPDATE tool_executions
                SET status = ?,
                    approval_decision = COALESCE(?, approval_decision),
                    result_json = COALESCE(?, result_json),
                    error_message = ?,
                    duration_ms = COALESCE(?, duration_ms),
                    completed_at = CASE
                        WHEN ? IN ('rejected', 'cancelled', 'success', 'error', 'timed_out')
                            THEN COALESCE(completed_at, CURRENT_TIMESTAMP)
                        ELSE completed_at
                    END
                WHERE id = ?
                  AND status NOT IN ('rejected', 'cancelled', 'success', 'error', 'timed_out')
                """,
                (
                    status,
                    approval_decision,
                    json.dumps(result, ensure_ascii=False, default=str) if result is not None else None,
                    error,
                    duration_ms,
                    status,
                    execution_id,
                ),
            )
            await db.commit()
            return cursor.rowcount > 0

    async def list(self, limit: int = 100, conversation_id: Optional[str] = None):
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if conversation_id:
                cursor = await db.execute("SELECT * FROM tool_executions WHERE conversation_id = ? ORDER BY created_at DESC LIMIT ?", (conversation_id, limit))
            else:
                cursor = await db.execute("SELECT * FROM tool_executions ORDER BY created_at DESC LIMIT ?", (limit,))
            rows = await cursor.fetchall()
        return [dict(row) for row in rows]

activity_repository = ActivityRepository()
