"""Persistent MCP server lifecycle orchestration.

MCPClientManager remains the sole owner of live MCP connections. This module
only restores enabled configurations from SQLite at application startup.
"""
import json
import logging
from pathlib import Path
from typing import Any

import aiosqlite

from ..config import settings
from .manager import mcp_manager
from .supervisor import mcp_supervisor

logger = logging.getLogger("agentdesk.mcp.lifecycle")


async def restore_enabled_servers(
    db_path: str | Path | None = None,
    manager: Any = mcp_manager,
    supervisor: Any = mcp_supervisor,
) -> dict[str, int]:
    """Attempt every enabled server independently; never abort app startup."""
    path = Path(db_path or settings.DB_PATH)
    summary = {"attempted": 0, "connected": 0, "failed": 0}

    async with aiosqlite.connect(path) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT id, name, transport_type, command, args_json, url,
                   env_json, headers_json, is_sensitive
            FROM mcp_servers
            WHERE is_enabled = 1
            ORDER BY created_at ASC
            """
        )
        rows = await cursor.fetchall()

    for row in rows:
        summary["attempted"] += 1
        config = {
            "server_id": row["id"], "server_name": row["name"],
            "transport_type": row["transport_type"], "command": row["command"],
            "args": json.loads(row["args_json"]) if row["args_json"] else None,
            "url": row["url"], "env": json.loads(row["env_json"]) if row["env_json"] else None,
            "headers": json.loads(row["headers_json"]) if row["headers_json"] else None,
            "is_sensitive": bool(row["is_sensitive"]),
        }
        supervisor.track_server(**config)
        try:
            await manager.connect_server(**config)
            summary["connected"] += 1
            logger.info("Restored enabled MCP server '%s'", row["name"])
        except Exception as exc:
            # Do not log config dictionaries: they may contain credentials.
            summary["failed"] += 1
            logger.warning(
                "Could not restore MCP server '%s' (%s): %s",
                row["name"], row["id"], type(exc).__name__,
            )

    logger.info(
        "MCP startup restoration finished: %s connected, %s failed, %s attempted",
        summary["connected"], summary["failed"], summary["attempted"],
    )
    return summary
