import json
import sys

from loguru import logger

from app.context import conversation_id_ctx, request_id_ctx, task_id_ctx, trace_id_ctx, user_id_ctx
from app.infrastructure.config import get_settings


def _serialize(record: dict) -> str:
    payload = {
        "timestamp": record["time"].isoformat(),
        "level": record["level"].name,
        "message": record["message"],
        "request_id": request_id_ctx.get(),
        "trace_id": trace_id_ctx.get(),
        "user_id": user_id_ctx.get(),
        "conversation_id": conversation_id_ctx.get(),
        "task_id": task_id_ctx.get(),
        **record["extra"],
    }
    return json.dumps(payload, ensure_ascii=False, default=str)


def setup_logging() -> None:
    root = get_settings().storage.root / "logs"
    root.mkdir(parents=True, exist_ok=True)
    logger.remove()
    logger.add(sys.stderr, level="INFO")
    logger.add(root / "app.jsonl", serialize=False, rotation="10 MB", retention="14 days", format=lambda r: _serialize(r))
