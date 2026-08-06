from contextvars import ContextVar

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")
trace_id_ctx: ContextVar[str] = ContextVar("trace_id", default="")
user_id_ctx: ContextVar[int | None] = ContextVar("user_id", default=None)
conversation_id_ctx: ContextVar[int | None] = ContextVar("conversation_id", default=None)
task_id_ctx: ContextVar[str] = ContextVar("task_id", default="")
