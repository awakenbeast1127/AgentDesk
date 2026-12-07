import aiosqlite
import logging
from pathlib import Path
from ..config import settings

logger = logging.getLogger("agentdesk.db")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL, -- 'user' | 'assistant' | 'tool' | 'system'
    content TEXT NOT NULL,
    tool_calls_json TEXT,
    tool_call_id TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS mcp_servers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    transport_type TEXT NOT NULL, -- 'stdio' | 'streamable_http' | 'sse'
    command TEXT,
    args_json TEXT,
    url TEXT,
    env_json TEXT,
    headers_json TEXT,
    is_enabled INTEGER DEFAULT 1,
    is_sensitive INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tool_executions (
    id TEXT PRIMARY KEY,
    conversation_id TEXT,
    server_name TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    arguments_json TEXT,
    result_json TEXT,
    status TEXT NOT NULL, -- 'pending_approval' | 'approved' | 'rejected' | 'cancelled' | 'running' | 'success' | 'error' | 'timed_out'
    error_message TEXT,
    duration_ms INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    server_id TEXT,
    approval_decision TEXT DEFAULT 'not_required',
    completed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS agent_plans (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    goal TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'planning',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS agent_plan_steps (
    id TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL,
    step_number INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    depends_on_json TEXT NOT NULL DEFAULT '[]',
    result TEXT,
    error TEXT,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    FOREIGN KEY(plan_id) REFERENCES agent_plans(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS agent_memories (
    id TEXT PRIMARY KEY,
    content TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    source TEXT NOT NULL DEFAULT 'user',
    confidence REAL NOT NULL DEFAULT 1.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS conversation_summaries (
    conversation_id TEXT PRIMARY KEY,
    summary TEXT NOT NULL,
    message_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);
"""

async def init_db():
    db_path = settings.DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(db_path) as db:
        await db.executescript(SCHEMA_SQL)
        # Forward-only migration for databases created before Phase 4.
        cursor = await db.execute("PRAGMA table_info(tool_executions)")
        columns = {row[1] for row in await cursor.fetchall()}
        migrations = {
            "server_id": "ALTER TABLE tool_executions ADD COLUMN server_id TEXT",
            "approval_decision": "ALTER TABLE tool_executions ADD COLUMN approval_decision TEXT DEFAULT 'not_required'",
            "completed_at": "ALTER TABLE tool_executions ADD COLUMN completed_at TIMESTAMP",
        }
        for column, statement in migrations.items():
            if column not in columns:
                await db.execute(statement)
        # Recover incomplete executions left behind by a previous process crash.
        await db.execute(
            "UPDATE tool_executions SET status = 'timed_out', approval_decision = 'expired', "
            "error_message = 'Application restarted before approval was received.', "
            "completed_at = CURRENT_TIMESTAMP WHERE status = 'pending_approval'"
        )
        await db.execute(
            "UPDATE tool_executions SET status = 'error', "
            "error_message = 'Application restarted before execution completed.', "
            "completed_at = CURRENT_TIMESTAMP WHERE status IN ('approved', 'running')"
        )
        await db.commit()
    logger.info(f"Database initialized at {db_path}")

async def get_db():
    async with aiosqlite.connect(settings.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        yield db
