"""In-memory approval rendezvous for pending agent tool calls."""
from __future__ import annotations
import asyncio
import logging
from typing import Any, Awaitable, Callable

logger = logging.getLogger("agentdesk.approvals")

class ApprovalManager:
    def __init__(self, timeout_seconds: int = 300):
        self.timeout_seconds = timeout_seconds
        self._pending: dict[str, asyncio.Future[bool]] = {}
        self._scopes: dict[str, str] = {}
        self._lock = asyncio.Lock()

    async def request(self, *, execution_id: str, payload: dict[str, Any], notify: Callable[[dict[str, Any]], Awaitable[None]], scope: str = "default") -> bool | None:
        loop = asyncio.get_running_loop()
        future: asyncio.Future[bool] = loop.create_future()
        async with self._lock:
            self._pending[execution_id] = future
            self._scopes[execution_id] = scope
        try:
            await notify({"type": "approval_required", "execution_id": execution_id, **payload})
            try:
                return await asyncio.wait_for(future, timeout=self.timeout_seconds)
            except asyncio.TimeoutError:
                logger.info("Approval request %s expired", execution_id)
                return None
        finally:
            async with self._lock:
                self._pending.pop(execution_id, None)
                self._scopes.pop(execution_id, None)

    async def resolve(self, execution_id: str, approved: bool) -> bool:
        async with self._lock:
            future = self._pending.get(execution_id)
            if future is None or future.done():
                return False
            future.set_result(bool(approved))
            return True

    async def cancel_scope(self, scope: str) -> None:
        async with self._lock:
            execution_ids = [key for key, value in self._scopes.items() if value == scope]
            pending = [self._pending.pop(key) for key in execution_ids if key in self._pending]
            for key in execution_ids:
                self._scopes.pop(key, None)
        for future in pending:
            if not future.done():
                future.set_result(False)

approval_manager = ApprovalManager()
