from __future__ import annotations

import json
from pathlib import Path

import httpx

from app.infrastructure.config import get_settings
from app.infrastructure.storage import storage_service


async def db_query(query: str, user_id: int, conversation_id: int, file_name: str = "query_result.csv") -> dict:
    settings = get_settings()
    workspace = storage_service.conversation_dir("workspace", user_id, conversation_id)
    safe_name = Path(file_name).name
    if not settings.data_agent.enabled:
        return {
            "success": False,
            "error": "Data Agent is disabled",
            "path": "",
            "fields": [],
            "preview_rows": [],
            "row_count": 0,
        }
    url = settings.data_agent.base_url.rstrip("/") + settings.data_agent.query_path
    final: dict | None = None
    source_name = "db_query"
    timeout = httpx.Timeout(settings.data_agent.timeout_seconds, read=settings.data_agent.timeout_seconds)
    # Internal Data Agent traffic must not be routed through a workstation or
    # container HTTP proxy; doing so commonly turns localhost calls into 502s.
    async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
        async with client.stream("POST", url, json={"query": query}) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                event = json.loads(line[5:].strip())
                if event.get("type") == "result":
                    final = event.get("data")
                    source_name = event.get("source_name", source_name)
    if final is None:
        raise RuntimeError("Data Agent did not return a result event")
    path = workspace / safe_name
    if isinstance(final, list):
        import pandas as pd

        frame = pd.DataFrame(final)
        frame.to_csv(path, index=False)
        preview = frame.head(10).to_dict(orient="records")
        fields = list(frame.columns)
        row_count = len(frame)
    else:
        path = path.with_suffix(".json")
        path.write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf-8")
        preview, fields, row_count = [final], list(final) if isinstance(final, dict) else [], 1
    return {"success": True, "path": str(path.relative_to(workspace)).replace("\\", "/"),
            "source_name": source_name,
            "fields": fields, "preview_rows": preview, "row_count": row_count,
            "pandas_read_hint": f"pd.read_{'csv' if path.suffix == '.csv' else 'json'}('{path.name}')"}


def return_file(relative_path: str, user_id: int, conversation_id: int, kind: str = "exports") -> dict:
    path = storage_service.require_file(kind, user_id, conversation_id, relative_path)
    return {"success": True, "path": relative_path, "raw_name": path.name,
            "mime_type": "text/html" if path.suffix == ".html" else "application/octet-stream",
            "size": path.stat().st_size}
