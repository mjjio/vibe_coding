from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

from app.application.errors import NotFoundError
from app.application.ports import FileAsset
from app.infrastructure.database import SessionLocal
from app.infrastructure.message_mapper import entity_to_schema
from app.infrastructure.models import (
    AnalysisResult,
    AnalysisTask,
    Attachment,
    ContextSummary,
    Conversation,
    Message,
    SystemConfig,
    TaskLog,
    WebsocketTokenAudit,
    utcnow,
)
from app.infrastructure.storage import storage_service
from app.schemas import AttachmentOut


class SqlChatGateway:
    @staticmethod
    async def _owned(db, conversation_id: int, user_id: int) -> Conversation:
        conversation = await db.scalar(select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
            Conversation.status != "deleted",
        ))
        if not conversation:
            raise NotFoundError("会话不存在")
        return conversation

    async def list_conversations(self, user_id: int) -> list[Conversation]:
        async with SessionLocal() as db:
            rows = await db.scalars(select(Conversation).where(
                Conversation.user_id == user_id, Conversation.status != "deleted")
                .order_by(Conversation.last_message_at.desc(), Conversation.created_at.desc()))
            return list(rows.all())

    async def create_conversation(self, user_id: int, title: str, is_draft: bool) -> Conversation:
        async with SessionLocal() as db:
            conversation = Conversation(user_id=user_id, title=title, is_draft=is_draft)
            db.add(conversation)
            await db.commit()
            await db.refresh(conversation)
        for kind in ("uploads", "exports", "workspace"):
            storage_service.conversation_dir(kind, user_id, conversation.id)
        return conversation

    async def update_conversation(self, user_id: int, conversation_id: int,
                                  title: str | None, status: str | None) -> Conversation:
        async with SessionLocal() as db:
            conversation = await self._owned(db, conversation_id, user_id)
            if title is not None:
                conversation.title = title
            if status is not None:
                conversation.status = status
            await db.commit()
            await db.refresh(conversation)
            return conversation

    async def delete_conversations(self, user_id: int, conversation_ids: list[int], cancel_task) -> list[int]:
        deleted_ids: list[int] = []
        for conversation_id in conversation_ids:
            async with SessionLocal() as db:
                conversation = await self._owned(db, conversation_id, user_id)
                if conversation.active_task_id:
                    await cancel_task(user_id, conversation.active_task_id)
                conversation.status, conversation.deleted_at = "deleted", utcnow()
                conversation.active_task_id = None
                task_ids = list((await db.scalars(select(AnalysisTask.id).where(
                    AnalysisTask.conversation_id == conversation_id))).all())
                if task_ids:
                    await db.execute(delete(TaskLog).where(TaskLog.task_id.in_(task_ids)))
                for model in (AnalysisResult, AnalysisTask, Attachment, ContextSummary, Message,
                              WebsocketTokenAudit):
                    await db.execute(delete(model).where(model.conversation_id == conversation_id))
                await db.commit()
            storage_service.delete_conversation_files(user_id, conversation_id)
            deleted_ids.append(conversation_id)
        return deleted_ids

    async def conversation_exists(self, user_id: int, conversation_id: int) -> bool:
        async with SessionLocal() as db:
            return await db.scalar(select(Conversation.id).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
                Conversation.status != "deleted",
            )) is not None

    async def list_messages(self, user_id: int, conversation_id: int) -> list[dict]:
        async with SessionLocal() as db:
            await self._owned(db, conversation_id, user_id)
            rows = (await db.scalars(select(Message).where(
                Message.conversation_id == conversation_id).order_by(Message.context_seq))).all()
            return [entity_to_schema(row).model_dump(mode="json") for row in rows]

    async def upload_attachment(self, user_id: int, conversation_id: int, upload) -> AttachmentOut:
        async with SessionLocal() as db:
            await self._owned(db, conversation_id, user_id)
            path, size, sha256, mime = await storage_service.save_upload(upload, user_id, conversation_id)
            entity = Attachment(conversation_id=conversation_id, file_name=upload.filename or path.name,
                                file_path=path.name, file_type=mime, file_size=size, sha256=sha256,
                                parse_status="success")
            db.add(entity)
            await db.commit()
            await db.refresh(entity)
            return AttachmentOut(attachment_id=entity.id, raw_name=entity.file_name,
                                 path=entity.file_path, mime_type=entity.file_type,
                                 size=entity.file_size, parse_status=entity.parse_status,
                                 created_at=entity.created_at)

    async def list_attachments(self, user_id: int, conversation_id: int) -> list[AttachmentOut]:
        async with SessionLocal() as db:
            await self._owned(db, conversation_id, user_id)
            rows = (await db.scalars(select(Attachment).where(
                Attachment.conversation_id == conversation_id).order_by(Attachment.created_at))).all()
            return [AttachmentOut(attachment_id=x.id, raw_name=x.file_name, path=x.file_path,
                                  mime_type=x.file_type, size=x.file_size,
                                  parse_status=x.parse_status,
                                  created_at=x.created_at) for x in rows]

    async def delete_attachment(self, user_id: int, attachment_id: str) -> None:
        async with SessionLocal() as db:
            entity = await db.get(Attachment, attachment_id)
            if not entity:
                raise NotFoundError("附件不存在")
            await self._owned(db, entity.conversation_id, user_id)
            path = storage_service.resolve_relative("uploads", user_id, entity.conversation_id,
                                                    entity.file_path)
            await db.delete(entity)
            await db.commit()
        path.unlink(missing_ok=True)

    async def get_attachment(self, user_id: int, attachment_id: str) -> FileAsset:
        async with SessionLocal() as db:
            entity = await db.get(Attachment, attachment_id)
            if not entity:
                raise NotFoundError("附件不存在")
            await self._owned(db, entity.conversation_id, user_id)
            path = storage_service.require_file("uploads", user_id, entity.conversation_id,
                                                entity.file_path)
            return FileAsset(path=path, media_type=entity.file_type, filename=entity.file_name)

    async def audit_websocket_token(self, user_id: int, token: str, ttl: int) -> None:
        async with SessionLocal() as db:
            db.add(WebsocketTokenAudit(
                user_id=user_id,
                token=hashlib.sha256(token.encode()).hexdigest(),
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl),
            ))
            await db.commit()


class SqlTaskQueryGateway:
    @staticmethod
    async def _owned(db, task_id: str, user_id: int) -> AnalysisTask:
        task = await db.scalar(select(AnalysisTask).where(
            AnalysisTask.id == task_id, AnalysisTask.user_id == user_id))
        if not task:
            raise NotFoundError("任务不存在")
        return task

    async def get_task(self, user_id: int, task_id: str) -> dict:
        async with SessionLocal() as db:
            task = await self._owned(db, task_id, user_id)
            return {"task_id": task.id, "task_status": task.task_status,
                    "current_step": task.current_step, "started_at": task.started_at,
                    "finished_at": task.finished_at, "error_message": task.error_message}

    async def get_logs(self, user_id: int, task_id: str) -> list[dict]:
        async with SessionLocal() as db:
            await self._owned(db, task_id, user_id)
            rows = (await db.scalars(select(TaskLog).where(
                TaskLog.task_id == task_id).order_by(TaskLog.seq_no))).all()
            return [{"seq_no": x.seq_no, "type": x.log_type, "payload": x.metadata_json,
                     "created_at": x.created_at} for x in rows]

    async def get_result(self, user_id: int, task_id: str) -> dict:
        async with SessionLocal() as db:
            await self._owned(db, task_id, user_id)
            result = await db.scalar(select(AnalysisResult).where(AnalysisResult.task_id == task_id))
            if not result:
                raise NotFoundError("结果尚未生成")
            return {"result_id": result.id, "task_id": task_id,
                    "problem_definition": result.problem_definition,
                    "key_metrics": result.key_metrics_json,
                    "evidence_list": result.evidence_list_json,
                    "conclusion_text": result.conclusion_text,
                    "missing_data_text": result.missing_data_text,
                    "next_action_text": result.next_action_text,
                    "files": {"markdown": result.result_file_path,
                              "html": result.report_html_path}}

    async def get_result_file(self, user_id: int, task_id: str, output_format: str) -> FileAsset:
        async with SessionLocal() as db:
            task = await self._owned(db, task_id, user_id)
            result = await db.scalar(select(AnalysisResult).where(AnalysisResult.task_id == task_id))
            if not result:
                raise NotFoundError("结果尚未生成")
            relative = result.report_html_path if output_format == "html" else result.result_file_path
            path = storage_service.require_file("exports", user_id, task.conversation_id, relative)
            media = "text/html" if output_format == "html" else "text/markdown"
            return FileAsset(path=path, media_type=media, filename=path.name)


class SqlAdminGateway:
    async def list_configs(self) -> list[dict]:
        async with SessionLocal() as db:
            rows = (await db.scalars(select(SystemConfig))).all()
            return [{"config_key": x.config_key, "config_value": x.config_value,
                     "config_group": x.config_group, "updated_at": x.updated_at} for x in rows]
