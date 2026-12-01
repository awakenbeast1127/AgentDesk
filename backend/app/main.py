import sys
import json
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import aiosqlite

from .config import settings
from .db.database import init_db
from .api.conversations import router as conversations_router
from .api.settings_api import router as settings_router
from .api.ws import router as ws_router
from .api.servers import router as servers_router
from .activity.routes import router as activity_router
from .api.agent_runtime import router as agent_runtime_router
from .mcp.manager import mcp_manager
from .mcp.lifecycle import restore_enabled_servers
from .mcp.supervisor import mcp_supervisor

logging.basicConfig(
    level=logging.INFO if settings.DEBUG else logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("agentdesk")

async def seed_default_test_servers():
    """Seed built-in test MCP server in SQLite if table is empty."""
    async with aiosqlite.connect(settings.DB_PATH) as db:
        cursor = await db.execute("SELECT COUNT(*) FROM mcp_servers")
        count = (await cursor.fetchone())[0]
        if count == 0:
            logger.info("Seeding default test MCP servers in SQLite...")
            # Local stdio test server
            await db.execute(
                "INSERT INTO mcp_servers (id, name, transport_type, command, args_json, url, is_enabled, is_sensitive) "
                "VALUES (?, ?, ?, ?, ?, ?, 1, 0)",
                (
                    "default-stdio-test",
                    "Local Test Server (stdio)",
                    "stdio",
                    sys.executable,
                    json.dumps(["-m", "backend.app.mcp.test_server"]),
                    None
                )
            )
            # Streamable HTTP test server entry (disabled by default until started via --http)
            await db.execute(
                "INSERT INTO mcp_servers (id, name, transport_type, command, args_json, url, is_enabled, is_sensitive) "
                "VALUES (?, ?, ?, ?, ?, ?, 0, 0)",
                (
                    "default-http-test",
                    "Local Test Server (Streamable HTTP)",
                    "streamable_http",
                    None,
                    None,
                    "http://127.0.0.1:8001/mcp"
                )
            )
            await db.commit()

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing AgentDesk backend...")
    await init_db()
    await seed_default_test_servers()
    # Each server is restored independently; a failed server never blocks startup.
    await restore_enabled_servers()
    await mcp_supervisor.start()
    yield
    logger.info("Stopping MCP supervisor and cleaning up sessions...")
    await mcp_supervisor.stop()
    await mcp_manager.cleanup_all()
    logger.info("AgentDesk backend shutdown completed.")

app = FastAPI(
    title="AgentDesk MCP Host API",
    description="Backend host for MCP agent and client manager",
    version="0.2.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # For development Vite frontend
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(conversations_router)
app.include_router(settings_router)
app.include_router(ws_router)
app.include_router(servers_router)
app.include_router(activity_router)
app.include_router(agent_runtime_router)

@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "app": "AgentDesk",
        "version": "0.2.0",
        "model": settings.GEMINI_MODEL
    }
