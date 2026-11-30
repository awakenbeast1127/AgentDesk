import asyncio
import pytest
from backend.app.mcp.models import ServerStatusEnum
from backend.app.mcp.supervisor import MCPServerSupervisor

class FakeManager:
    def __init__(self): self.statuses = {}; self.calls = 0; self.failures = 1
    def get_server_status(self, sid): return {"status": self.statuses.get(sid, ServerStatusEnum.ERROR)}
    async def connect_server(self, **config):
        self.calls += 1
        if self.failures:
            self.failures -= 1; self.statuses[config["server_id"]] = ServerStatusEnum.ERROR
            raise ConnectionError("simulated outage")
        self.statuses[config["server_id"]] = ServerStatusEnum.CONNECTED
        return []

def config(sid): return {"server_id": sid, "server_name": sid, "transport_type": "stdio", "command": "python"}

@pytest.mark.asyncio
async def test_supervisor_retries_and_recovers():
    manager=FakeManager(); sup=MCPServerSupervisor(manager,poll_interval=.01,base_backoff=.01,max_backoff=.02,max_retries=3)
    sup.track_server(**config("a")); await sup.start()
    try:
        for _ in range(100):
            if manager.statuses.get("a") == ServerStatusEnum.CONNECTED: break
            await asyncio.sleep(.01)
        assert manager.statuses["a"] == ServerStatusEnum.CONNECTED
        assert manager.calls == 2
    finally: await sup.stop()

@pytest.mark.asyncio
async def test_manual_pause_prevents_reconnect():
    manager=FakeManager(); sup=MCPServerSupervisor(manager,poll_interval=.01,base_backoff=.01)
    sup.track_server(**config("b")); sup.pause_server("b"); await sup.start()
    try:
        await asyncio.sleep(.05); assert manager.calls == 0
        assert not sup.get_recovery_status("b")["supervised"]
    finally: await sup.stop()

@pytest.mark.asyncio
async def test_retry_limit_is_enforced():
    class Failing(FakeManager):
        async def connect_server(self, **config):
            self.calls += 1; self.statuses[config["server_id"]] = ServerStatusEnum.ERROR
            raise ConnectionError("still unavailable")
    manager=Failing(); sup=MCPServerSupervisor(manager,poll_interval=.005,base_backoff=.005,max_backoff=.005,max_retries=2)
    sup.track_server(**config("c")); await sup.start()
    try:
        for _ in range(100):
            if manager.calls >= 2:
                break
            await asyncio.sleep(0.01)

        assert manager.calls == 2
        assert sup.get_recovery_status("c")["retry_attempt"] == 2
    finally: await sup.stop()
