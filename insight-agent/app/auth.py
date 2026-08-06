"""Deprecated compatibility facade for the layered security implementation."""

from app.api.security import auth_middleware, current_user, require_admin
from app.container import services

token_store = services.tokens

__all__ = ["auth_middleware", "current_user", "require_admin", "token_store"]
