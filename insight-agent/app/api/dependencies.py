from fastapi import Request, WebSocket

from app.application.services import AdminService, AuthService, ChatService, TaskService


def get_chat_service(connection: Request | WebSocket) -> ChatService:
    return connection.app.state.services.chat


def get_task_service(connection: Request | WebSocket) -> TaskService:
    return connection.app.state.services.tasks


def get_admin_service(request: Request) -> AdminService:
    return request.app.state.services.admin


def get_auth_service(request: Request) -> AuthService:
    return request.app.state.services.auth
