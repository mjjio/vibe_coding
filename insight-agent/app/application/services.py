from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.application.errors import AppError, AuthError, NotFoundError, PermissionDeniedError
from app.application.ports import (
    AdminGateway,
    ChatGateway,
    FileAsset,
    IdentityGateway,
    TaskGateway,
    TaskQueryGateway,
    TokenGateway,
)


class ChatService:
    def __init__(self, gateway: ChatGateway, tasks: TaskGateway, tokens: TokenGateway,
                 websocket_ttl: Callable[[], int]) -> None:
        self.gateway = gateway
        self.tasks = tasks
        self.tokens = tokens
        self.websocket_ttl = websocket_ttl

    async def list_conversations(self, user_id: int) -> list[Any]:
        return await self.gateway.list_conversations(user_id)

    async def create_conversation(self, user_id: int, title: str, is_draft: bool) -> Any:
        return await self.gateway.create_conversation(user_id, title, is_draft)

    async def update_conversation(self, user_id: int, conversation_id: int,
                                  title: str | None, status: str | None) -> Any:
        if status is not None and status not in {"active", "archived"}:
            raise AppError("状态必须为 active 或 archived")
        return await self.gateway.update_conversation(user_id, conversation_id, title, status)

    async def delete_conversations(self, user_id: int, conversation_ids: list[int]) -> list[int]:
        return await self.gateway.delete_conversations(user_id, conversation_ids, self.tasks.cancel)

    async def ensure_conversation(self, user_id: int, conversation_id: int) -> None:
        if not await self.gateway.conversation_exists(user_id, conversation_id):
            raise NotFoundError("会话不存在")

    async def list_messages(self, user_id: int, conversation_id: int) -> list[dict]:
        return await self.gateway.list_messages(user_id, conversation_id)

    async def upload_attachment(self, user_id: int, conversation_id: int, upload: Any) -> Any:
        return await self.gateway.upload_attachment(user_id, conversation_id, upload)

    async def list_attachments(self, user_id: int, conversation_id: int) -> list[Any]:
        return await self.gateway.list_attachments(user_id, conversation_id)

    async def delete_attachment(self, user_id: int, attachment_id: str) -> None:
        await self.gateway.delete_attachment(user_id, attachment_id)

    async def get_attachment(self, user_id: int, attachment_id: str) -> FileAsset:
        return await self.gateway.get_attachment(user_id, attachment_id)

    async def create_websocket_token(self, user_id: int) -> tuple[str, int]:
        ttl = self.websocket_ttl()
        token = await self.tokens.create(user_id, ttl)
        await self.gateway.audit_websocket_token(user_id, token, ttl)
        return token, ttl

    async def consume_websocket_token(self, token: str) -> int | None:
        return await self.tokens.consume(token)


class TaskService:
    def __init__(self, runtime: TaskGateway, queries: TaskQueryGateway) -> None:
        self.runtime = runtime
        self.queries = queries

    async def create(self, user_id: int, conversation_id: int, request_id: str, text: str) -> str:
        return await self.runtime.create(user_id, conversation_id, request_id, text)

    async def cancel(self, user_id: int, task_id: str) -> None:
        await self.runtime.cancel(user_id, task_id)

    def subscribe(self, conversation_id: int) -> Any:
        return self.runtime.subscribe(conversation_id)

    def unsubscribe(self, conversation_id: int, queue: Any) -> None:
        self.runtime.unsubscribe(conversation_id, queue)

    async def get_task(self, user_id: int, task_id: str) -> dict:
        return await self.queries.get_task(user_id, task_id)

    async def get_logs(self, user_id: int, task_id: str) -> list[dict]:
        return await self.queries.get_logs(user_id, task_id)

    async def get_result(self, user_id: int, task_id: str) -> dict:
        return await self.queries.get_result(user_id, task_id)

    async def get_result_file(self, user_id: int, task_id: str, output_format: str) -> FileAsset:
        return await self.queries.get_result_file(user_id, task_id, output_format)


class AdminService:
    def __init__(self, gateway: AdminGateway, reload_config: Callable[[], Any], settings: Callable[[], Any]) -> None:
        self.gateway = gateway
        self.reload_config = reload_config
        self.settings = settings

    async def list_configs(self) -> list[dict]:
        return await self.gateway.list_configs()

    def reload(self) -> dict:
        settings = self.reload_config()
        return {"status": "success", "message": "配置已重新加载", "config_version": "1",
                "model": settings.model.model}

    def health(self) -> dict:
        settings = self.settings()
        return {"status": "healthy", "components": {"database": "up", "redis": "optional"},
                "data_agent_enabled": settings.data_agent.enabled,
                "model_provider": settings.model.provider}

    @staticmethod
    def mcp_tools() -> dict:
        return {"services": [], "message": "在 configs 中配置并白名单启用 MCP 服务"}


class AuthService:
    def __init__(self, gateway: IdentityGateway) -> None:
        self.gateway = gateway

    async def authenticate(self, authorization: str):
        return await self.gateway.authenticate(authorization)

    @staticmethod
    def current_user(request):
        user = getattr(request.state, "user", None)
        if not user:
            raise AuthError()
        return user

    def require_admin(self, request):
        user = self.current_user(request)
        if user.role != "system_admin":
            raise PermissionDeniedError()
        return user
