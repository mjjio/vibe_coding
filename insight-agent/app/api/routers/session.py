from fastapi import APIRouter, Request

from app.api.security import current_user
from app.schemas import CurrentUser

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/me", response_model=CurrentUser)
async def me(request: Request):
    return current_user(request)
