from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from vulnagent.infrastructure.auth import resolve_session
from vulnagent.infrastructure.database import SessionLocal
from vulnagent.infrastructure.models import EventOutbox, Project

router = APIRouter(tags=["stream"])


@router.websocket("/api/projects/{project_id}/stream")
async def project_stream(websocket: WebSocket, project_id: int):
    user = await resolve_session(websocket.cookies.get("session_id", ""))
    if user is None:
        await websocket.close(code=4401, reason="Unauthorized")
        return
    async with SessionLocal() as db:
        project = await db.get(Project, project_id)
        if project is None or (user.role != "admin" and project.created_by != user.id):
            await websocket.close(code=4403, reason="Forbidden")
            return
    await websocket.accept()
    last_seq = int(websocket.query_params.get("last_event_seq", "0"))
    try:
        while True:
            async with SessionLocal() as db:
                events = (await db.scalars(select(EventOutbox).where(
                    EventOutbox.project_id == project_id, EventOutbox.event_seq > last_seq
                ).order_by(EventOutbox.event_seq).limit(100))).all()
            for event in events:
                await websocket.send_json({
                    "event_id": event.id,
                    "event_seq": event.event_seq,
                    "event_type": event.event_type,
                    "project_id": project_id,
                    "occurred_at": event.created_at.isoformat(),
                    "payload": event.payload_json,
                })
                last_seq = event.event_seq
            try:
                message = await asyncio.wait_for(websocket.receive_text(), timeout=0.5)
                if message == "ping":
                    await websocket.send_text("pong")
            except TimeoutError:
                continue
    except WebSocketDisconnect:
        return
