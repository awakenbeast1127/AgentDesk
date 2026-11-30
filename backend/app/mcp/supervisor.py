"""Bounded runtime recovery coordinator. MCPClientManager owns all sessions."""
import asyncio
import logging
from typing import Any
from .manager import mcp_manager
from .models import ServerStatusEnum

logger = logging.getLogger("agentdesk.mcp.supervisor")

class MCPServerSupervisor:
    def __init__(self, manager: Any = mcp_manager, *, poll_interval: float = 1.0,
                 base_backoff: float = 2.0, max_backoff: float = 30.0,
                 max_retries: int = 5) -> None:
        self.manager = manager
        self.poll_interval = max(0.001, poll_interval)
        self.base_backoff = max(0.001, base_backoff)
        self.max_backoff = max(self.base_backoff, max_backoff)
        self.max_retries = max(1, max_retries)
        self._configs: dict[str, dict[str, Any]] = {}
        self._attempts: dict[str, int] = {}
        self._next_retry: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._task: asyncio.Task | None = None
        self._stopping = False

    def track_server(self, **config: Any) -> None:
        sid = str(config["server_id"])
        self._configs[sid] = dict(config)
        self._attempts.setdefault(sid, 0)
        self._next_retry.setdefault(sid, 0.0)
        self._locks.setdefault(sid, asyncio.Lock())

    def pause_server(self, server_id: str) -> None:
        self._configs.pop(server_id, None)
        self._attempts.pop(server_id, None)
        self._next_retry.pop(server_id, None)

    def retry_now(self, server_id: str) -> bool:
        if server_id not in self._configs: return False
        self._attempts[server_id] = 0
        self._next_retry[server_id] = 0.0
        return True

    def get_recovery_status(self, server_id: str) -> dict[str, Any]:
        tracked = server_id in self._configs
        return {"supervised": tracked, "retry_attempt": self._attempts.get(server_id, 0),
                "max_retries": self.max_retries,
                "retry_scheduled": tracked and self._attempts.get(server_id, 0) < self.max_retries
                and self.manager.get_server_status(server_id).get("status") != ServerStatusEnum.CONNECTED}

    async def start(self) -> None:
        if self._task is None or self._task.done():
            self._stopping = False
            self._task = asyncio.create_task(self._monitor_loop(), name="mcp-server-supervisor")

    async def stop(self) -> None:
        self._stopping = True
        task, self._task = self._task, None
        if task is not None and not task.done():
            task.cancel()
            try: await task
            except asyncio.CancelledError: pass

    async def _monitor_loop(self) -> None:
        while not self._stopping:
            now = asyncio.get_running_loop().time()
            for sid in list(self._configs):
                if self._stopping: break
                state = self.manager.get_server_status(sid).get("status")
                if state in (ServerStatusEnum.CONNECTED, ServerStatusEnum.CONNECTING): continue
                if self._attempts.get(sid, 0) >= self.max_retries: continue
                if now >= self._next_retry.get(sid, 0.0): await self._attempt_reconnect(sid)
            await asyncio.sleep(self.poll_interval)

    async def _attempt_reconnect(self, sid: str) -> None:
        lock = self._locks.setdefault(sid, asyncio.Lock())
        if lock.locked(): return
        async with lock:
            config = self._configs.get(sid)
            if config is None or self._stopping: return
            state = self.manager.get_server_status(sid).get("status")
            if state in (ServerStatusEnum.CONNECTED, ServerStatusEnum.CONNECTING): return
            attempt = self._attempts.get(sid, 0) + 1
            self._attempts[sid] = attempt
            try:
                await self.manager.connect_server(**config)
                self._attempts[sid] = 0
                self._next_retry[sid] = 0.0
                logger.info("MCP server '%s' recovered", sid)
            except asyncio.CancelledError: raise
            except Exception as exc:
                delay = min(self.base_backoff * (2 ** (attempt - 1)), self.max_backoff)
                self._next_retry[sid] = asyncio.get_running_loop().time() + delay
                logger.warning("MCP recovery attempt %s/%s failed for '%s' (%s); retry in %.1fs",
                               attempt, self.max_retries, sid, type(exc).__name__, delay)

mcp_supervisor = MCPServerSupervisor()
