from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from app.api.dependencies import get_task_service
from app.api.security import current_user

router = APIRouter(prefix="/api", tags=["tasks-results"])


@router.get("/tasks/{task_id}")
async def get_task(task_id: str, request: Request):
    return await get_task_service(request).get_task(current_user(request).id, task_id)


@router.post("/tasks/{task_id}/cancel")
async def cancel_task(task_id: str, request: Request):
    await get_task_service(request).cancel(current_user(request).id, task_id)
    return {"status": "cancel_requested"}


@router.get("/tasks/{task_id}/logs")
async def task_logs(task_id: str, request: Request):
    return await get_task_service(request).get_logs(current_user(request).id, task_id)


@router.get("/results/{task_id}")
async def get_result(task_id: str, request: Request):
    return await get_task_service(request).get_result(current_user(request).id, task_id)


@router.get("/results/{task_id}/download")
async def download_result(task_id: str, format: str, request: Request):
    asset = await get_task_service(request).get_result_file(current_user(request).id, task_id, format)
    return FileResponse(asset.path, media_type=asset.media_type, filename=asset.filename,
                        headers={"X-Content-Type-Options": "nosniff"})
