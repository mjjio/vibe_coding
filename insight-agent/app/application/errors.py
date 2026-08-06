class AppError(Exception):
    code = "APP_ERROR"
    status_code = 400
    message = "请求处理失败"

    def __init__(self, message: str | None = None, detail: dict | str | None = None):
        self.message = message or self.message
        self.detail = detail
        super().__init__(self.message)


class NotFoundError(AppError):
    code = "NOT_FOUND"
    status_code = 404
    message = "资源不存在"


class AuthError(AppError):
    code = "UNAUTHORIZED"
    status_code = 401
    message = "身份认证失败"


class PermissionDeniedError(AppError):
    code = "FORBIDDEN"
    status_code = 403
    message = "权限不足"


class ConflictError(AppError):
    code = "CONFLICT"
    status_code = 409
