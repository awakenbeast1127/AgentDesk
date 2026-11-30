import uuid
import json
import time
import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, Query
import aiosqlite

from ..db.database import get_db
from ..mcp.manager import mcp_manager
from ..mcp.supervisor import mcp_supervisor
from ..mcp.models import (
    MCPServerConfig,
    ServerCreateRequest,
    MCPTool,
    ToolExecutionRequest,
    ServerStatusEnum,
    TransportTypeEnum
)

logger = logging.getLogger("agentdesk.api.servers")
router = APIRouter(prefix="/api", tags=["mcp_servers"])


@router.get("/servers", response_model=List[MCPServerConfig])
async def list_servers(db: aiosqlite.Connection = Depends(get_db)):
    """List all configured MCP servers along with their live connection status."""
    cursor = await db.execute(
        "SELECT id, name, transport_type, command, args_json, url, env_json, headers_json, is_enabled, is_sensitive, created_at FROM mcp_servers ORDER BY created_at ASC"
    )
    rows = await cursor.fetchall()
    servers: List[MCPServerConfig] = []

    for r in rows:
        server_id = r["id"]
        live_info = mcp_manager.get_server_status(server_id)
        tools = mcp_manager.get_server_tools(server_id)

        args = json.loads(r["args_json"]) if r["args_json"] else None

        servers.append(MCPServerConfig(
            id=server_id,
            name=r["name"],
            transport_type=TransportTypeEnum(r["transport_type"]),
            command=r["command"],
            args=args,
            url=r["url"],
            is_enabled=bool(r["is_enabled"]),
            is_sensitive=bool(r["is_sensitive"]),
            status=live_info.get("status", ServerStatusEnum.DISCONNECTED),
            error_message=live_info.get("error_message"),
            tool_count=len(tools),
            tools=tools if live_info.get("status") == ServerStatusEnum.CONNECTED else None
        ))
    return servers


@router.post("/servers", response_model=MCPServerConfig)
async def create_server(
        server_in: ServerCreateRequest,
        db: aiosqlite.Connection = Depends(get_db)
):
    """Add a new MCP server configuration."""
    server_id = str(uuid.uuid4())
    args_json = json.dumps(server_in.args) if server_in.args else None
    env_json = json.dumps(server_in.env) if server_in.env else None
    headers_json = json.dumps(server_in.headers) if server_in.headers else None

    try:
        await db.execute(
            "INSERT INTO mcp_servers (id, name, transport_type, command, args_json, url, env_json, headers_json, is_enabled, is_sensitive) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (
                server_id,
                server_in.name,
                server_in.transport_type.value,
                server_in.command,
                args_json,
                server_in.url,
                env_json,
                headers_json,
                1 if server_in.is_sensitive else 0
            )
        )
        await db.commit()
    except Exception as e:
        logger.error(f"Failed to create server in db: {e}")
        raise HTTPException(status_code=400, detail=f"Failed to create server: {e}")

    return MCPServerConfig(
        id=server_id,
        name=server_in.name,
        transport_type=server_in.transport_type,
        command=server_in.command,
        args=server_in.args,
        url=server_in.url,
        is_enabled=True,
        is_sensitive=server_in.is_sensitive,
        status=ServerStatusEnum.DISCONNECTED,
        tool_count=0
    )


@router.post("/servers/{server_id}/connect")
async def connect_server(
        server_id: str,
        db: aiosqlite.Connection = Depends(get_db)
):
    """Connect to a configured MCP server and dynamically discover its tools."""
    cursor = await db.execute("SELECT * FROM mcp_servers WHERE id = ?", (server_id,))
    row = await cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Server not found")
    if not bool(row["is_enabled"]):
        raise HTTPException(status_code=409, detail="Server is disabled. Enable it before connecting.")

    args = json.loads(row["args_json"]) if row["args_json"] else None
    env = json.loads(row["env_json"]) if row["env_json"] else None
    headers = json.loads(row["headers_json"]) if row["headers_json"] else None

    try:
        config = {
            "server_id": row["id"],
            "server_name": row["name"],
            "transport_type": row["transport_type"],
            "command": row["command"],
            "args": args,
            "url": row["url"],
            "env": env,
            "headers": headers,
            "is_sensitive": bool(row["is_sensitive"]),
        }
        tools = await mcp_manager.connect_server(**config)
        mcp_supervisor.track_server(**config)
        return {
            "status": "connected",
            "server_id": server_id,
            "tool_count": len(tools),
            "tools": tools
        }
    except Exception as e:
        logger.error(f"Connect failed for server {server_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to connect server: {str(e)}")


@router.post("/servers/{server_id}/disconnect")
async def disconnect_server(server_id: str):
    """Disconnect an active MCP server."""
    mcp_supervisor.pause_server(server_id)
    await mcp_manager.disconnect_server(server_id)
    return {"status": "disconnected", "server_id": server_id}


@router.delete("/servers/{server_id}")
async def delete_server(
        server_id: str,
        db: aiosqlite.Connection = Depends(get_db)
):
    """Disconnect and delete an MCP server configuration."""
    mcp_supervisor.pause_server(server_id)
    await mcp_manager.disconnect_server(server_id)
    await db.execute("DELETE FROM mcp_servers WHERE id = ?", (server_id,))
    await db.commit()
    return {"status": "deleted", "server_id": server_id}


@router.post("/servers/{server_id}/enable")
async def enable_server(
        server_id: str,
        db: aiosqlite.Connection = Depends(get_db)
):
    """Enable a server and immediately attempt to connect it."""
    cursor = await db.execute("SELECT * FROM mcp_servers WHERE id = ?", (server_id,))
    row = await cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Server not found")

    await db.execute("UPDATE mcp_servers SET is_enabled = 1 WHERE id = ?", (server_id,))
    await db.commit()
    try:
        config = {"server_id": row["id"], "server_name": row["name"],
                  "transport_type": row["transport_type"], "command": row["command"],
                  "args": json.loads(row["args_json"]) if row["args_json"] else None,
                  "url": row["url"], "env": json.loads(row["env_json"]) if row["env_json"] else None,
                  "headers": json.loads(row["headers_json"]) if row["headers_json"] else None,
                  "is_sensitive": bool(row["is_sensitive"])}
        tools = await mcp_manager.connect_server(**config)
        mcp_supervisor.track_server(**config)
        return {"status": "connected", "enabled": True, "server_id": server_id,
                "tool_count": len(tools)}
    except Exception as exc:
        logger.warning("Enabled server %s could not connect (%s)", server_id, type(exc).__name__)
        raise HTTPException(status_code=502,
                            detail="Server is enabled but connection failed. Check its configuration and status.")


@router.post("/servers/{server_id}/disable")
async def disable_server(
        server_id: str,
        db: aiosqlite.Connection = Depends(get_db)
):
    """Disable a server and close its live connection."""
    cursor = await db.execute("SELECT id FROM mcp_servers WHERE id = ?", (server_id,))
    row = await cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Server not found")

    await db.execute("UPDATE mcp_servers SET is_enabled = 0 WHERE id = ?", (server_id,))
    await db.commit()
    mcp_supervisor.pause_server(server_id)
    await mcp_manager.disconnect_server(server_id)
    return {"status": "disconnected", "enabled": False, "server_id": server_id}


@router.get("/tools", response_model=List[MCPTool])
async def list_tools(q: Optional[str] = Query(None, description="Search query")):
    """List all dynamically discovered tools across all currently connected MCP servers."""
    return mcp_manager.get_all_tools(search=q)


@router.post("/tools/execute")
async def execute_tool(request: ToolExecutionRequest):
    """Block the legacy direct-execution path.

    Tool Catalog calls must be initiated through agent chat so they pass through
    the same approval and audit pipeline as model-selected MCP calls.
    """
    raise HTTPException(
        status_code=409,
        detail=(
            "Direct tool execution is disabled. Run the request in AgentDesk chat "
            "and approve the tool call when prompted."
        ),
    )
