from fastapi import APIRouter, Request

from app.api.dependencies import get_admin_service
from app.api.security import require_admin

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/configs")
async def configs(request: Request):
    require_admin(request)
    return await get_admin_service(request).list_configs()


@router.post("/reload")
async def reload_config(request: Request):
    require_admin(request)
    return get_admin_service(request).reload()


@router.get("/health")
async def admin_health(request: Request):
    require_admin(request)
    return get_admin_service(request).health()


@router.get("/mcp-tools")
async def mcp_tools(request: Request):
    require_admin(request)
    return get_admin_service(request).mcp_tools()
