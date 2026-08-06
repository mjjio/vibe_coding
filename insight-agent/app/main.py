from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from app.api.error_handlers import register_exception_handlers
from app.api.routers import admin, chat, session, tasks
from app.api.security import auth_middleware
from app.container import services
from app.context import request_id_ctx, trace_id_ctx
from app.infrastructure.config import ROOT_DIR, get_settings
from app.infrastructure.database import close_database, create_schema
from app.infrastructure.logging import setup_logging
from app.infrastructure.task_runtime import task_supervisor


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    for kind in ("uploads", "exports", "workspace"):
        (get_settings().storage.root / kind).mkdir(parents=True, exist_ok=True)
    await create_schema()
    await task_supervisor.recover_interrupted()
    yield
    await task_supervisor.shutdown()
    await services.tokens.close()
    await close_database()


settings = get_settings()
app = FastAPI(title="Insight Agent API", version="0.1.0", lifespan=lifespan)
app.state.services = services
app.middleware("http")(auth_middleware)


@app.middleware("http")
async def trace_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    trace_id = request.headers.get("X-Trace-ID", request_id)
    rt, tt = request_id_ctx.set(request_id), trace_id_ctx.set(trace_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"], response.headers["X-Trace-ID"] = request_id, trace_id
        return response
    finally:
        request_id_ctx.reset(rt)
        trace_id_ctx.reset(tt)


app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
register_exception_handlers(app)
app.include_router(chat.router)
app.include_router(chat.compat_router)
app.include_router(tasks.router)
app.include_router(admin.router)
app.include_router(session.router)


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.api_route("/auth-api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def auth_proxy(path: str, request: Request):
    upstream = get_settings().auth.base_url.rstrip("/") + "/" + path.lstrip("/")
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.request(request.method, upstream, content=await request.body(),
                                        params=request.query_params,
                                        headers={k: v for k, v in request.headers.items()
                                                 if k.lower() not in {"host", "content-length"}})
    excluded = {"content-encoding", "transfer-encoding", "connection"}
    return Response(response.content, status_code=response.status_code, media_type=response.headers.get("content-type"),
                    headers={k: v for k, v in response.headers.items() if k.lower() not in excluded})


STATIC_DIR = ROOT_DIR / "app" / "static" / "dist"
ASSETS_DIR = STATIC_DIR / "assets"
if ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_spa(full_path: str):
    path = "/" + full_path
    excluded = ("/api", "/auth-api", "/assets", "/health", "/docs", "/openapi.json", "/redoc")
    if any(path == prefix or path.startswith(prefix + "/") for prefix in excluded):
        from fastapi import HTTPException
        raise HTTPException(404)
    entry = STATIC_DIR / "index.html"
    if entry.exists():
        return FileResponse(entry)
    return {"name": "insight-agent", "api_docs": "/docs"}
