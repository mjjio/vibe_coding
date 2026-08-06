"""Infrastructure implementation of the asynchronous task runtime."""

from __future__ import annotations

import asyncio
import uuid
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import func, select

from app.application.errors import ConflictError, NotFoundError
from app.infrastructure.analysis_agent import analysis_engine
from app.infrastructure.database import SessionLocal
from app.infrastructure.message_mapper import schema_to_entity, text_message
from app.infrastructure.models import (
    AnalysisResult,
    AnalysisTask,
    Conversation,
    Message,
    TaskLog,
    TaskStatus,
)
from app.infrastructure.reporting import render_reports
from app.schemas import EventEnvelope


def now() -> datetime:
    return datetime.now(timezone.utc)


class TaskSupervisor:
    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task] = {}
        self._cancel: dict[str, asyncio.Event] = {}
        self._subscribers: dict[int, set[asyncio.Queue]] = defaultdict(set)
        self._semaphore: asyncio.Semaphore | None = None

    def subscribe(self, conversation_id: int) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=500)
        self._subscribers[conversation_id].add(queue)
        return queue

    def unsubscribe(self, conversation_id: int, queue: asyncio.Queue) -> None:
        self._subscribers[conversation_id].discard(queue)

    async def recover_interrupted(self) -> None:
        async with SessionLocal() as db:
            tasks = (await db.scalars(select(AnalysisTask).where(AnalysisTask.task_status == TaskStatus.running.value))).all()
            for task in tasks:
                task.task_status = TaskStatus.failed.value
                task.current_step = "interrupted"
                task.error_message = "PROCESS_RESTARTED"
                task.finished_at = now()
                conversation = await db.get(Conversation, task.conversation_id)
                if conversation and conversation.active_task_id == task.id:
                    conversation.active_task_id = None
            await db.commit()

    async def create(self, user_id: int, conversation_id: int, request_id: str, input_text: str) -> str:
        async with SessionLocal() as db:
            existing = await db.scalar(select(AnalysisTask).where(
                AnalysisTask.user_id == user_id, AnalysisTask.request_id == request_id))
            if existing:
                return existing.id
            conversation = await db.scalar(select(Conversation).where(
                Conversation.id == conversation_id, Conversation.user_id == user_id,
                Conversation.status != "deleted").with_for_update())
            if not conversation:
                raise NotFoundError("会话不存在")
            if conversation.status == "archived":
                raise ConflictError("归档会话不能启动分析")
            if conversation.active_task_id:
                raise ConflictError("当前会话已有运行任务")
            task = AnalysisTask(conversation_id=conversation_id, user_id=user_id,
                                request_id=request_id, input_text=input_text)
            db.add(task)
            await db.flush()
            conversation.active_task_id = task.id
            conversation.is_draft = False
            next_seq = (await db.scalar(select(func.coalesce(func.max(Message.context_seq), -1)).where(
                Message.conversation_id == conversation_id))) + 1
            user_message = text_message("user", input_text, next_seq)
            db.add(schema_to_entity(user_message, conversation_id, task.id))
            conversation.last_message_at = now()
            await db.commit()
        cancel_event = asyncio.Event()
        self._cancel[task.id] = cancel_event
        self._tasks[task.id] = asyncio.create_task(self._run(task.id, cancel_event))
        return task.id

    async def cancel(self, user_id: int, task_id: str) -> None:
        async with SessionLocal() as db:
            task = await db.scalar(select(AnalysisTask).where(AnalysisTask.id == task_id,
                                                               AnalysisTask.user_id == user_id))
            if not task:
                raise NotFoundError("任务不存在")
            task.cancel_requested_at = now()
            await db.commit()
        event = self._cancel.get(task_id)
        if event:
            event.set()
        running = self._tasks.get(task_id)
        if running:
            running.cancel()

    async def _emit(self, task_id: str, conversation_id: int, event_type: str, payload: dict) -> None:
        async with SessionLocal() as db:
            seq = (await db.scalar(select(func.coalesce(func.max(TaskLog.seq_no), 0)).where(
                TaskLog.task_id == task_id))) + 1
            db.add(TaskLog(task_id=task_id, seq_no=seq, log_type=event_type,
                           log_content=str(payload), metadata_json=payload))
            await db.commit()
        event = EventEnvelope(event_id=str(uuid.uuid4()), event_seq=seq, type=event_type,
                              task_id=task_id, conversation_id=conversation_id, timestamp=now(), payload=payload)
        for queue in list(self._subscribers[conversation_id]):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                _ = queue.get_nowait()
                queue.put_nowait(event)

    async def _run(self, task_id: str, cancel_event: asyncio.Event) -> None:
        from app.infrastructure.config import get_settings

        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(get_settings().runtime.max_concurrent_tasks)
        async with self._semaphore:
            async with SessionLocal() as db:
                task = await db.get(AnalysisTask, task_id)
                if not task:
                    return
                task.task_status, task.current_step, task.started_at = "running", "starting", now()
                await db.commit()
                conversation_id, user_id, problem = task.conversation_id, task.user_id, task.input_text
            await self._emit(task_id, conversation_id, "message_start",
                             {"task_id": task_id, "conversation_id": conversation_id})

            async def emit(kind: str, payload: dict) -> None:
                if cancel_event.is_set():
                    raise asyncio.CancelledError
                await self._emit(task_id, conversation_id, kind, payload)

            try:
                result = await analysis_engine.analyze(problem, user_id, conversation_id, emit)
                markdown, md_path, html_path = render_reports(result, user_id, conversation_id, task_id)
                async with SessionLocal() as db:
                    task = await db.get(AnalysisTask, task_id)
                    db.add(AnalysisResult(task_id=task_id, conversation_id=conversation_id,
                        problem_definition=result.problem_definition,
                        key_metrics_json=[m.model_dump(mode="json") for m in result.key_metrics],
                        evidence_list_json=[e.model_dump(mode="json") for e in result.evidence_list],
                        conclusion_text=result.conclusion_text, missing_data_text=result.missing_data_text,
                        next_action_text=result.next_action_text, result_markdown=markdown,
                        result_file_path=md_path, report_html_path=html_path))
                    next_seq = (await db.scalar(select(func.coalesce(func.max(Message.context_seq), -1)).where(
                        Message.conversation_id == conversation_id))) + 1
                    assistant = text_message("assistant", result.conclusion_text, next_seq)
                    db.add(schema_to_entity(assistant, conversation_id, task_id))
                    task.task_status, task.current_step, task.finished_at = "success", "done", now()
                    conversation = await db.get(Conversation, conversation_id)
                    conversation.active_task_id = None
                    conversation.last_message_at = now()
                    await db.commit()
                    result_id = (await db.scalar(select(AnalysisResult.id).where(AnalysisResult.task_id == task_id)))
                await self._emit(task_id, conversation_id, "result_ready", {"task_id": task_id, "result_id": result_id})
                await self._emit(task_id, conversation_id, "done", {"task_id": task_id, "finished_at": now().isoformat()})
            except asyncio.CancelledError:
                await self._finish_error(task_id, conversation_id, "cancelled", "任务已取消")
            except Exception as exc:
                await self._finish_error(task_id, conversation_id, "failed", str(exc))
            finally:
                self._tasks.pop(task_id, None)
                self._cancel.pop(task_id, None)

    async def _finish_error(self, task_id: str, conversation_id: int, status: str, message: str) -> None:
        async with SessionLocal() as db:
            task = await db.get(AnalysisTask, task_id)
            if task:
                task.task_status, task.current_step, task.finished_at = status, status, now()
                task.error_message = message
            conversation = await db.get(Conversation, conversation_id)
            if conversation and conversation.active_task_id == task_id:
                conversation.active_task_id = None
            await db.commit()
        await self._emit(task_id, conversation_id, "task_status", {"task_status": status, "current_step": status})
        await self._emit(task_id, conversation_id, "error" if status == "failed" else "done",
                         {"task_id": task_id, "error_message": message})

    async def shutdown(self) -> None:
        for task in list(self._tasks.values()):
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks.values(), return_exceptions=True)


task_supervisor = TaskSupervisor()
