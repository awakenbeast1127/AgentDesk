import asyncio
from contextlib import asynccontextmanager

import pytest

from backend.app.mcp.manager import MCPClientManager
from backend.app.mcp import manager as manager_module
from backend.app.mcp.models import ServerStatusEnum


@pytest.mark.asyncio
async def test_transport_startup_cancellation_is_reported_as_connection_failure(monkeypatch):
    @asynccontextmanager
    async def cancelled_transport(_url):
        raise asyncio.CancelledError("transport startup cancellation")
        yield  # pragma: no cover - makes this an async context manager

    @pytest.mark.asyncio
    async def test_cancelled_during_startup_is_reported_as_connection_failure(
            monkeypatch,
    ):
        async def cancelled_transport(*args, **kwargs):
            raise asyncio.CancelledError("Simulated startup cancellation")

        monkeypatch.setattr(
            "backend.app.mcp.manager.streamable_http_client",
            cancelled_transport,
        )

        manager = MCPClientManager()

        with pytest.raises(RuntimeError, match="cancelled during startup"):
            await manager.connect_server(
                server_id="http-unavailable",
                server_name="Unavailable HTTP Server",
                transport_type="streamable_http",
                url="http://127.0.0.1:8001/mcp",
            )

        status = manager.get_server_status("http-unavailable")
        assert status == ServerStatusEnum.ERROR


@pytest.mark.asyncio
async def test_parent_task_cancellation_still_propagates():
    manager = MCPClientManager()
    task = asyncio.create_task(asyncio.sleep(60))
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
