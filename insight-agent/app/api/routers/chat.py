from __future__ import annotations

import asyncio

from fastapi import (
    APIRouter,
    File,
    Form,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import FileResponse

from app.api.dependencies import get_chat_service, get_task_service
from app.api.security import current_user
from app.schemas import (
    AttachmentOut,
    ConversationCreate,
    ConversationDelete,
    ConversationOut,
    ConversationUpdate,
    WebSocketChatRequest,
    WebSocketTokenOut,
)

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.get("/ls", response_model=list[ConversationOut])
async def list_conversations(request: Request):
    return await get_chat_service(request).list_conversations(current_user(request).id)


@router.post("/create", response_model=ConversationOut)
async def create_conversation(body: ConversationCreate, request: Request):
    return await get_chat_service(request).create_conversation(current_user(request).id, body.title, body.is_draft)


@router.post("/update", response_model=ConversationOut)
async def update_conversation(body: ConversationUpdate, request: Request):
    return await get_chat_service(request).update_conversation(current_user(request).id,
                                                               body.conversation_id,
                                                               body.title, body.status)


@router.post("/archive", response_model=ConversationOut)
async def archive_conversation(body: ConversationUpdate, request: Request):
    return await update_conversation(body, request)


@router.post("/delete")
async def delete_conversations(body: ConversationDelete, request: Request):
    ids = await get_chat_service(request).delete_conversations(current_user(request).id,
                                                               body.conversation_ids)
    return {"deleted_conversation_ids": ids}


@router.get("/ls/{conversation_id}")
async def conversation_messages(conversation_id: int, request: Request):
    return await get_chat_service(request).list_messages(current_user(request).id, conversation_id)


@router.post("/attachment/upload", response_model=AttachmentOut)
async def upload_attachment(request: Request, conversation_id: int = Form(), file: UploadFile = File()):
    return await get_chat_service(request).upload_attachment(current_user(request).id,
                                                             conversation_id, file)


@router.get("/attachments", response_model=list[AttachmentOut])
async def list_attachments(conversation_id: int, request: Request):
    return await get_chat_service(request).list_attachments(current_user(request).id, conversation_id)


@router.post("/attachment/delete")
async def delete_attachment(attachment_id: str, request: Request):
    await get_chat_service(request).delete_attachment(current_user(request).id, attachment_id)
    return {"status": "deleted"}


@router.get("/attachment/get")
async def get_attachment(attachment_id: str, request: Request):
    asset = await get_chat_service(request).get_attachment(current_user(request).id, attachment_id)
    return FileResponse(asset.path, media_type=asset.media_type, filename=asset.filename,
                        headers={"X-Content-Type-Options": "nosniff"})


@router.post("/ws-token", response_model=WebSocketTokenOut)
async def create_ws_token(request: Request):
    token, ttl = await get_chat_service(request).create_websocket_token(current_user(request).id)
    return WebSocketTokenOut(websocket_token=token, expires_in=ttl)


@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket, conversation_id: int = Query(),
                         websocket_token: str = Query()):
    chats = get_chat_service(websocket)
    tasks = get_task_service(websocket)
    user_id = await chats.consume_websocket_token(websocket_token)
    if user_id is None:
        await websocket.close(code=4401)
        return
    try:
        await chats.ensure_conversation(user_id, conversation_id)
    except Exception:
        await websocket.close(code=4404)
        return
    await websocket.accept()
    queue = tasks.subscribe(conversation_id)

    async def sender():
        while True:
            event = await queue.get()
            await websocket.send_json(event.model_dump(mode="json"))

    sender_task = asyncio.create_task(sender())
    try:
        while True:
            body = WebSocketChatRequest.model_validate(await websocket.receive_json())
            if body.type == "ping":
                await websocket.send_json({"type": "pong"})
            elif body.type == "cancel" and body.task_id:
                await tasks.cancel(user_id, body.task_id)
            elif body.type == "analyze" and body.message:
                if body.message.role != "user":
                    await websocket.send_json({"type": "error", "payload": {
                        "error_message": "只接受 user 消息"}})
                    continue
                task_id = await tasks.create(user_id, conversation_id, body.request_id,
                                             body.message.text)
                await websocket.send_json({"type": "ack", "task_id": task_id,
                                           "conversation_id": conversation_id})
    except WebSocketDisconnect:
        pass
    finally:
        sender_task.cancel()
        tasks.unsubscribe(conversation_id, queue)


compat_router = APIRouter(prefix="/api/attachment", include_in_schema=False)
compat_router.add_api_route("/upload", upload_attachment, methods=["POST"])
compat_router.add_api_route("/delete", delete_attachment, methods=["POST"])
compat_router.add_api_route("/get", get_attachment, methods=["GET"])
