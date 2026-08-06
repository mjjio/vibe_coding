import io
import uuid


def test_health_and_conversation_crud(client):
    assert client.get("/health").json() == {"status": "healthy"}
    created = client.post("/api/chat/create", json={"title": "验收会话", "is_draft": True})
    assert created.status_code == 200, created.text
    conversation = created.json()
    assert conversation["title"] == "验收会话"
    conversation_id = conversation["conversation_id"]

    items = client.get("/api/chat/ls").json()
    assert any(x["conversation_id"] == conversation_id for x in items)

    archived = client.post("/api/chat/archive", json={
        "conversation_id": conversation_id, "status": "archived"
    })
    assert archived.json()["status"] == "archived"
    restored = client.post("/api/chat/archive", json={
        "conversation_id": conversation_id, "status": "active"
    })
    assert restored.json()["status"] == "active"


def test_attachment_upload_download_delete(client):
    conversation = client.post("/api/chat/create", json={"title": "附件", "is_draft": True}).json()
    conversation_id = conversation["conversation_id"]
    uploaded = client.post(
        "/api/chat/attachment/upload",
        data={"conversation_id": str(conversation_id)},
        files={"file": ("evidence.csv", io.BytesIO(b"metric,value\nconversion,0.032\n"), "text/csv")},
    )
    assert uploaded.status_code == 200, uploaded.text
    attachment = uploaded.json()
    downloaded = client.get("/api/chat/attachment/get", params={"attachment_id": attachment["attachment_id"]})
    assert downloaded.status_code == 200
    assert b"conversion" in downloaded.content
    assert client.post("/api/chat/attachment/delete", params={"attachment_id": attachment["attachment_id"]}).status_code == 200


def test_full_websocket_analysis_and_result(client):
    conversation = client.post("/api/chat/create", json={"title": "完整链路", "is_draft": True}).json()
    conversation_id = conversation["conversation_id"]
    token = client.post("/api/chat/ws-token").json()["websocket_token"]
    event_types = []
    task_id = None
    with client.websocket_connect(
        f"/api/chat/ws/chat?conversation_id={conversation_id}&websocket_token={token}"
    ) as ws:
        ws.send_json({
            "type": "analyze",
            "request_id": f"pytest-full-chain-{uuid.uuid4()}",
            "message": {"role": "user", "parts": [{"type": "text", "text": "分析转化率下降原因"}]},
        })
        for _ in range(30):
            event = ws.receive_json()
            event_types.append(event["type"])
            task_id = event.get("task_id") or task_id
            if event["type"] == "done":
                break
    assert task_id
    assert {"ack", "message_start", "tool_start", "tool_finish", "result_ready", "done"}.issubset(event_types)
    task = client.get(f"/api/tasks/{task_id}").json()
    assert task["task_status"] == "success"
    result = client.get(f"/api/results/{task_id}")
    assert result.status_code == 200, result.text
    body = result.json()
    assert len(body["key_metrics"]) >= 1
    assert len(body["evidence_list"]) >= 1
    assert len(body["next_action_text"]) >= 2
    assert client.get(f"/api/results/{task_id}/download", params={"format": "html"}).status_code == 200


def test_delete_removes_conversation_from_list(client):
    conversation = client.post("/api/chat/create", json={"title": "待删除", "is_draft": True}).json()
    cid = conversation["conversation_id"]
    response = client.post("/api/chat/delete", json={"conversation_ids": [cid]})
    assert response.status_code == 200, response.text
    assert cid in response.json()["deleted_conversation_ids"]
    assert client.get(f"/api/chat/ls/{cid}").status_code == 404
