"""Deprecated compatibility facade for application errors and API handlers."""

from app.api.error_handlers import register_exception_handlers
from app.application.errors import (
    AppError,
    AuthError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)

__all__ = [
    "AppError", "AuthError", "ConflictError", "NotFoundError",
    "PermissionDeniedError", "register_exception_handlers",
]
