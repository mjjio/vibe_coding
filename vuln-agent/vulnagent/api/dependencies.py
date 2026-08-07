from fastapi import Cookie, HTTPException

from vulnagent.infrastructure.auth import resolve_session
from vulnagent.infrastructure.models import User


async def current_user(session_id: str = Cookie(default="")) -> User:
    user = await resolve_session(session_id)
    if user is None:
        raise HTTPException(status_code=401, detail="未登录或登录已过期")
    return user


def require_admin(user: User) -> None:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
