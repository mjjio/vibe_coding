from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from vulnagent.api.routers import config, projects, stream, system
from vulnagent.config import get_settings
from vulnagent.infrastructure.database import close_database, create_schema
from vulnagent.orchestration.recovery import reconcile_interrupted_eager_runs


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    for kind in ("sources", "runtime_logs", "reports", "workspace"):
        (settings.data_root / kind).mkdir(parents=True, exist_ok=True)
    await create_schema()
    if settings.celery_task_always_eager:
        await reconcile_interrupted_eager_runs()
    yield
    await close_database()


app = FastAPI(title="VulnAgent API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(system.router)
app.include_router(projects.router)
app.include_router(config.router)
app.include_router(stream.router)


@app.get("/health")
async def health():
    return {"status": "healthy", "executor_mode": get_settings().executor_mode}


FRONTEND_DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str):
        requested = (FRONTEND_DIST / path).resolve()
        if requested.is_file() and FRONTEND_DIST.resolve() in requested.parents:
            return FileResponse(requested)
        return FileResponse(FRONTEND_DIST / "index.html")
else:
    @app.get("/", include_in_schema=False)
    async def frontend_missing():
        return {"service": "VulnAgent API", "docs": "/docs", "frontend": "not built"}
