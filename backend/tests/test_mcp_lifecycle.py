import json
import pytest
import aiosqlite

from backend.app.mcp.lifecycle import restore_enabled_servers


class FakeManager:
    def __init__(self, failing_ids=()):
        self.failing_ids = set(failing_ids)
        self.connected = []

    async def connect_server(self, **config):
        if config["server_id"] in self.failing_ids:
            raise RuntimeError("simulated connection failure")
        self.connected.append(config)
        return []


@pytest.mark.asyncio
async def test_startup_restores_enabled_servers_and_isolates_failures(tmp_path):
    db_path = tmp_path / "lifecycle.db"
    async with aiosqlite.connect(db_path) as db:
        await db.execute("""
            CREATE TABLE mcp_servers (
                id TEXT PRIMARY KEY, name TEXT, transport_type TEXT,
                command TEXT, args_json TEXT, url TEXT, env_json TEXT,
                headers_json TEXT, is_enabled INTEGER, is_sensitive INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.executemany(
            """INSERT INTO mcp_servers
               (id, name, transport_type, command, args_json, url,
                env_json, headers_json, is_enabled, is_sensitive)
               VALUES (?, ?, 'stdio', 'python', ?, NULL, NULL, NULL, ?, 0)""",
            [
                ("server-a", "Server A", json.dumps(["a"]), 1),
                ("server-b", "Server B", json.dumps(["b"]), 1),
                ("server-off", "Disabled Server", json.dumps(["off"]), 0),
            ],
        )
        await db.commit()

    manager = FakeManager(failing_ids={"server-b"})
    result = await restore_enabled_servers(db_path, manager)

    assert result == {"attempted": 2, "connected": 1, "failed": 1}
    assert [item["server_id"] for item in manager.connected] == ["server-a"]
    assert manager.connected[0]["args"] == ["a"]
