import pytest
from fastapi.testclient import TestClient
from backend.app.activity.repository import activity_repository
from backend.app.agents.runtime import runtime
from backend.app.config import settings
from backend.app.main import app


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "api_endpoints.db"
    monkeypatch.setattr(settings, "DB_PATH", db_file)
    monkeypatch.setattr(runtime, "db_path", db_file)
    monkeypatch.setattr(activity_repository, "db_path", db_file)
    yield

def test_api_health():
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["app"] == "AgentDesk"

def test_api_conversations_crud():
    with TestClient(app) as client:
        # Create conversation
        create_res = client.post("/api/conversations", json={"title": "E2E Test Chat"})
        assert create_res.status_code == 200
        conv = create_res.json()
        conv_id = conv["id"]
        assert conv["title"] == "E2E Test Chat"

        # List conversations
        list_res = client.get("/api/conversations")
        assert list_res.status_code == 200
        all_convs = list_res.json()
        assert any(c["id"] == conv_id for c in all_convs)

        # Get conversation by id
        get_res = client.get(f"/api/conversations/{conv_id}")
        assert get_res.status_code == 200
        assert get_res.json()["id"] == conv_id

        # Delete conversation
        del_res = client.delete(f"/api/conversations/{conv_id}")
        assert del_res.status_code == 200

        # Verify deleted
        verify_del = client.get(f"/api/conversations/{conv_id}")
        assert verify_del.status_code == 404

def test_websocket_chat_stream():
    with TestClient(app) as client:
        # Create a conversation first
        create_res = client.post("/api/conversations", json={"title": "WebSocket Stream Test"})
        conv_id = create_res.json()["id"]

        # Connect to WebSocket
        with client.websocket_connect(f"/ws/chat/{conv_id}") as websocket:
            websocket.send_json({
                "type": "user_message",
                "content": "Hello AgentDesk!"
            })

            # Expect start message
            start_msg = websocket.receive_json()
            assert start_msg["type"] == "start"
            assert "message_id" in start_msg

            # Expect token chunks or done
            chunks = []
            while True:
                msg = websocket.receive_json()
                if msg["type"] == "chunk":
                    chunks.append(msg["content"])
                elif msg["type"] == "done":
                    break
                elif msg["type"] == "error":
                    pytest.fail(f"WebSocket reported error: {msg['error']}")

            assert len(chunks) > 0
            full_text = "".join(chunks)
            assert len(full_text) > 0

        # Clean up test conversation
        client.delete(f"/api/conversations/{conv_id}")
