"""Deprecated compatibility import; use app.api.routers.chat."""

from app.api.routers.chat import compat_router, router

__all__ = ["compat_router", "router"]
