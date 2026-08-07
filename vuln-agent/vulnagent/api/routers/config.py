from fastapi import APIRouter, Depends, HTTPException

from vulnagent.api.dependencies import current_user
from vulnagent.application import services
from vulnagent.application.services import ApplicationError
from vulnagent.domain.schemas import SystemConfigUpdate
from vulnagent.infrastructure.models import User

router = APIRouter(prefix="/api/config", tags=["config"])


@router.get("")
async def read(user: User = Depends(current_user)):
    try:
        return await services.read_configs(user)
    except ApplicationError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc


@router.put("")
async def update(body: SystemConfigUpdate, user: User = Depends(current_user)):
    try:
        return await services.update_configs(user, body)
    except ApplicationError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc
