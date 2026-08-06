from __future__ import annotations

import hashlib
import mimetypes
import re
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.application.errors import AppError, NotFoundError
from app.infrastructure.config import get_settings

SAFE_SUFFIX = re.compile(r"^\.[A-Za-z0-9]{1,10}$")


class StorageService:
    def __init__(self) -> None:
        self.root = get_settings().storage.root

    def conversation_dir(self, kind: str, user_id: int, conversation_id: int) -> Path:
        if kind not in {"uploads", "exports", "workspace"}:
            raise ValueError("Invalid storage kind")
        target = (self.root / kind / str(user_id) / str(conversation_id)).resolve()
        allowed = (self.root / kind).resolve()
        if allowed not in target.parents:
            raise AppError("存储路径越界")
        target.mkdir(parents=True, exist_ok=True)
        return target

    def resolve_relative(self, kind: str, user_id: int, conversation_id: int, relative: str) -> Path:
        base = self.conversation_dir(kind, user_id, conversation_id)
        if Path(relative).is_absolute() or "\x00" in relative:
            raise AppError("非法文件路径")
        target = (base / relative).resolve()
        if base != target and base not in target.parents:
            raise AppError("文件路径越界")
        return target

    async def save_upload(self, upload: UploadFile, user_id: int, conversation_id: int) -> tuple[Path, int, str, str]:
        settings = get_settings()
        suffix = Path(upload.filename or "").suffix.lower()
        suffix = suffix if SAFE_SUFFIX.fullmatch(suffix) else ""
        stored_name = f"{uuid.uuid4().hex}{suffix}"
        path = self.resolve_relative("uploads", user_id, conversation_id, stored_name)
        digest = hashlib.sha256()
        size = 0
        with path.open("xb") as target:
            while chunk := await upload.read(1024 * 1024):
                size += len(chunk)
                if size > settings.storage.max_file_bytes:
                    target.close()
                    path.unlink(missing_ok=True)
                    raise AppError("文件超过大小限制")
                digest.update(chunk)
                target.write(chunk)
        mime = upload.content_type or mimetypes.guess_type(upload.filename or "")[0] or "application/octet-stream"
        return path, size, digest.hexdigest(), mime

    def require_file(self, kind: str, user_id: int, conversation_id: int, relative: str) -> Path:
        path = self.resolve_relative(kind, user_id, conversation_id, relative)
        if not path.is_file():
            raise NotFoundError("文件不存在")
        return path

    def delete_conversation_files(self, user_id: int, conversation_id: int) -> None:
        import shutil

        for kind in ("uploads", "exports", "workspace"):
            target = (self.root / kind / str(user_id) / str(conversation_id)).resolve()
            allowed = (self.root / kind).resolve()
            if allowed in target.parents and target.exists():
                shutil.rmtree(target)


storage_service = StorageService()
