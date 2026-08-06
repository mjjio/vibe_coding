from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import select

from app.application.errors import NotFoundError
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import Attachment, Conversation
from app.infrastructure.storage import storage_service

MAX_ROWS_PER_FILE = 200
MAX_TEXT_CHARS = 20_000
MAX_TOTAL_CHARS = 80_000


def _frame_payload(frame: pd.DataFrame) -> dict[str, Any]:
    truncated = len(frame) > MAX_ROWS_PER_FILE
    frame = frame.head(MAX_ROWS_PER_FILE)
    rows = json.loads(frame.to_json(orient="records", date_format="iso", force_ascii=False))
    return {
        "kind": "table",
        "columns": [str(column) for column in frame.columns],
        "sampled_rows": len(rows),
        "truncated": truncated,
        "rows": rows,
    }


def _read_tabular(path: Path, suffix: str) -> dict[str, Any]:
    if suffix == ".csv":
        try:
            frame = pd.read_csv(path, nrows=MAX_ROWS_PER_FILE + 1, encoding="utf-8-sig")
        except UnicodeDecodeError:
            frame = pd.read_csv(path, nrows=MAX_ROWS_PER_FILE + 1, encoding="gb18030")
    elif suffix in {".xlsx", ".xls"}:
        frame = pd.read_excel(path, nrows=MAX_ROWS_PER_FILE + 1)
    else:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        frame = pd.DataFrame(payload if isinstance(payload, list) else [payload])
    return _frame_payload(frame)


def _read_text(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        text = path.read_text(encoding="gb18030")
    return {"kind": "text", "text": text[:MAX_TEXT_CHARS],
            "truncated": len(text) > MAX_TEXT_CHARS}


def _read_pdf(path: Path) -> dict[str, Any]:
    from pypdf import PdfReader

    reader = PdfReader(path)
    text = "\n".join((page.extract_text() or "") for page in reader.pages[:20])
    return {"kind": "document", "page_count": len(reader.pages),
            "text": text[:MAX_TEXT_CHARS], "truncated": len(text) > MAX_TEXT_CHARS}


def _read_docx(path: Path) -> dict[str, Any]:
    from docx import Document

    text = "\n".join(paragraph.text for paragraph in Document(path).paragraphs)
    return {"kind": "document", "text": text[:MAX_TEXT_CHARS],
            "truncated": len(text) > MAX_TEXT_CHARS}


def _read_file(path: Path, raw_name: str) -> dict[str, Any]:
    suffix = Path(raw_name).suffix.lower()
    if suffix in {".csv", ".xlsx", ".xls", ".json"}:
        return _read_tabular(path, suffix)
    if suffix in {".txt", ".md"}:
        return _read_text(path)
    if suffix == ".pdf":
        return _read_pdf(path)
    if suffix == ".docx":
        return _read_docx(path)
    raise ValueError(f"暂不支持解析 {suffix or '无扩展名'} 文件")


async def load_attachment_evidence(user_id: int, conversation_id: int) -> dict[str, Any]:
    async with SessionLocal() as db:
        owned = await db.scalar(select(Conversation.id).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
            Conversation.status != "deleted",
        ))
        if owned is None:
            raise NotFoundError("会话不存在")
        records = (await db.scalars(select(Attachment).where(
            Attachment.conversation_id == conversation_id).order_by(Attachment.created_at))).all()
        metadata = [(item.file_name, item.file_path, item.file_type, item.file_size,
                     item.parse_status) for item in records]

    files: list[dict[str, Any]] = []
    remaining = MAX_TOTAL_CHARS
    for raw_name, relative_path, mime_type, file_size, parse_status in metadata:
        item: dict[str, Any] = {
            "source_name": raw_name,
            "mime_type": mime_type,
            "file_size": file_size,
            "parse_status": parse_status,
        }
        try:
            path = storage_service.require_file("uploads", user_id, conversation_id, relative_path)
            content = await asyncio.to_thread(_read_file, path, raw_name)
            serialized = json.dumps(content, ensure_ascii=False, default=str)
            if len(serialized) > remaining:
                item["error"] = "附件证据总量超过分析上限，未载入此文件"
            else:
                item["content"] = content
                remaining -= len(serialized)
        except Exception as exc:
            item["error"] = str(exc)
        files.append(item)

    readable = sum(1 for item in files if "content" in item)
    return {"success": readable > 0, "file_count": len(files),
            "readable_file_count": readable, "files": files}
