"""Composition root. This is the only module that wires application ports to infrastructure."""

from dataclasses import dataclass

from app.application.services import AdminService, AuthService, ChatService, TaskService
from app.infrastructure.config import get_settings, reload_settings
from app.infrastructure.gateways import SqlAdminGateway, SqlChatGateway, SqlTaskQueryGateway
from app.infrastructure.security import RedisTokenGateway, SqlIdentityGateway
from app.infrastructure.task_runtime import task_supervisor


@dataclass(frozen=True)
class ServiceContainer:
    chat: ChatService
    tasks: TaskService
    admin: AdminService
    auth: AuthService
    tokens: RedisTokenGateway


token_gateway = RedisTokenGateway()
services = ServiceContainer(
    chat=ChatService(SqlChatGateway(), task_supervisor, token_gateway,
                     lambda: get_settings().runtime.websocket_token_ttl_seconds),
    tasks=TaskService(task_supervisor, SqlTaskQueryGateway()),
    admin=AdminService(SqlAdminGateway(), reload_settings, get_settings),
    auth=AuthService(SqlIdentityGateway()),
    tokens=token_gateway,
)
