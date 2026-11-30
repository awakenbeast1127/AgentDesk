import asyncio

import pytest

import backend.app.mcp.manager as manager_module
from backend.app.mcp.manager import MCPClientManager
from backend.app.mcp.models import ServerStatusEnum


@pytest.mark.asyncio
async def test_transport_cleanup_group_does_not_mask_connection_failure(monkeypatch):
    """A failed transport may also fail while AnyIO unwinds its context."""

    class BrokenExitStack:
        async def enter_async_context(self, context):
            raise OSError("HTTP endpoint is unavailable")

        async def aclose(self):
            # A BaseExceptionGroup models AnyIO's grouped cancellation during
            # cleanup of a partially-entered transport.
            raise BaseExceptionGroup(
                "transport cleanup failed",
                [asyncio.CancelledError("cancel scope cleanup")],
            )

    monkeypatch.setattr(
        "backend.app.mcp.manager.AsyncExitStack",
        BrokenExitStack,
    )

    manager = MCPClientManager()
    startup_future = asyncio.get_running_loop().create_future()
    owner = asyncio.create_task(
        manager._server_owner(
            server_id="unavailable-http",
            server_name="Unavailable HTTP Server",
            transport_type="streamable_http",
            command=None,
            args=None,
            url="http://127.0.0.1:8001/mcp",
            env=None,
            headers=None,
            is_sensitive=False,
            request_queue=asyncio.Queue(),
            startup_future=startup_future,
        )
    )

    with pytest.raises(OSError, match="HTTP endpoint is unavailable"):
        await owner

    with pytest.raises(OSError, match="HTTP endpoint is unavailable"):
        startup_future.result()

    status = manager.get_server_status("unavailable-http")
    assert status["status"] == ServerStatusEnum.ERROR
    assert "HTTP endpoint is unavailable" in status["error_message"]
