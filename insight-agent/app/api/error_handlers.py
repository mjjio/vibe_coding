from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.application.errors import AppError
from app.context import trace_id_ctx


def _body(exc: Exception, code: str, message: str, detail=None) -> dict:
    return {"code": code, "exc_type": type(exc).__name__, "message": message,
            "detail": detail, "trace_id": trace_id_ctx.get()}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError):
        return JSONResponse(_body(exc, exc.code, exc.message, exc.detail),
                            status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError):
        return JSONResponse(_body(exc, "VALIDATION_ERROR", "请求参数校验失败", exc.errors()),
                            status_code=422)

    @app.exception_handler(Exception)
    async def unexpected_handler(_: Request, exc: Exception):
        return JSONResponse(_body(exc, "INTERNAL_ERROR", "服务内部错误"), status_code=500)
