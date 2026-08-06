import asyncio
import io

from app.infrastructure.attachment_reader import load_attachment_evidence


def test_uploaded_csv_becomes_analysis_evidence(client):
    conversation = client.post("/api/chat/create", json={
        "title": "附件证据测试", "is_draft": True,
    }).json()
    conversation_id = conversation["conversation_id"]
    try:
        uploaded = client.post(
            "/api/chat/attachment/upload",
            data={"conversation_id": str(conversation_id)},
            files={"file": (
                "metrics.csv",
                io.BytesIO(b"period,product_id,impressions,orders\n2026-06,P001,100,10\n2026-07,P001,200,8\n"),
                "text/csv",
            )},
        )
        assert uploaded.status_code == 200, uploaded.text

        evidence = asyncio.run(load_attachment_evidence(1, conversation_id))
        assert evidence["success"] is True
        assert evidence["readable_file_count"] == 1
        file_evidence = evidence["files"][0]
        assert file_evidence["source_name"] == "metrics.csv"
        assert file_evidence["content"]["columns"] == [
            "period", "product_id", "impressions", "orders",
        ]
        assert file_evidence["content"]["rows"][1]["orders"] == 8
    finally:
        client.post("/api/chat/delete", json={"conversation_ids": [conversation_id]})
