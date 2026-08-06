from fastapi import Request
from fastapi.responses import JSONResponse

from app.application.errors import AuthError
from app.context import user_id_ctx

PUBLIC_PREFIXES = ("/assets", "/auth-api")
PUBLIC_EXACT = {"/health", "/docs", "/openapi.json", "/redoc"}


async def auth_middleware(request: Request, call_next):
    path = request.url.path
    public = (path in PUBLIC_EXACT or any(path.startswith(prefix) for prefix in PUBLIC_PREFIXES)
              or not path.startswith("/api"))
    if public:
        return await call_next(request)
    header = request.headers.get("Authorization", "")
    if not header and request.cookies.get("access_token"):
        header = f"Bearer {request.cookies['access_token']}"
    try:
        user = await request.app.state.services.auth.authenticate(header)
    except AuthError as exc:
        return JSONResponse(
            {
                "code": exc.code,
                "exc_type": type(exc).__name__,
                "message": exc.message,
                "detail": exc.detail,
            },
            status_code=exc.status_code,
        )
    request.state.user = user
    token = user_id_ctx.set(user.id)
    try:
        return await call_next(request)
    finally:
        user_id_ctx.reset(token)


def current_user(request: Request):
    return request.app.state.services.auth.current_user(request)


def require_admin(request: Request):
    return request.app.state.services.auth.require_admin(request)
