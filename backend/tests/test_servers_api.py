import sys
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

def test_servers_api_lifecycle():
    with TestClient(app) as client:
        # 1. List configured servers (should have seeded default test servers)
        servers_res = client.get("/api/servers")
        assert servers_res.status_code == 200
        servers = servers_res.json()
        assert len(servers) >= 2

        stdio_server = next((s for s in servers if s["transport_type"] == "stdio"), None)
        assert stdio_server is not None
        server_id = stdio_server["id"]

        # 2. Connect to stdio test server
        conn_res = client.post(f"/api/servers/{server_id}/connect")
        assert conn_res.status_code == 200
        conn_data = conn_res.json()
        assert conn_data["status"] == "connected"
        assert conn_data["tool_count"] >= 3

        # 3. Check tool catalog endpoint
        tools_res = client.get("/api/tools")
        assert tools_res.status_code == 200
        tools = tools_res.json()
        assert len(tools) >= 3
        assert any(t["name"] == "calculate" for t in tools)

        # 4. Search tool catalog
        calc_search = client.get("/api/tools?q=calculate")
        assert calc_search.status_code == 200
        calc_matches = calc_search.json()

        assert len(calc_matches) >= 2

        # Identically named tools must retain their individual server identities.
        matching_server_ids = {
            tool["server_id"] for tool in calc_matches
        }

        assert len(matching_server_ids) >= 2

        # 5. The legacy direct-execution endpoint must not bypass approval.
        exec_res = client.post("/api/tools/execute", json={
            "server_id": server_id,
            "tool_name": "calculate",
            "arguments": {"expression": "25 * 4 + 10"}
        })
        assert exec_res.status_code == 409
        assert "approve" in exec_res.json()["detail"].lower()

        # 6. Disconnect server
        disconn_res = client.post(f"/api/servers/{server_id}/disconnect")
        assert disconn_res.status_code == 200
        assert disconn_res.json()["status"] == "disconnected"

        # Verify the disconnected server's tools are removed,
        # while tools from other connected servers remain available.
        remaining_tools = client.get("/api/tools").json()

        assert all(
            tool["server_id"] != server_id
            for tool in remaining_tools
        )

        assert any(
            tool["server_id"] != server_id
            for tool in remaining_tools
        )