from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from sqlalchemy import func, select

from vulnagent.api.dependencies import current_user
from vulnagent.application import services
from vulnagent.application.services import ApplicationError, authenticate, initialize_system
from vulnagent.config import get_settings
from vulnagent.domain.schemas import (
    CurrentUser,
    InitRequest,
    LoginRequest,
    UserCreate,
    UserOut,
    UserStatusUpdate,
)
from vulnagent.infrastructure.auth import create_session, revoke_session
from vulnagent.infrastructure.database import SessionLocal
from vulnagent.infrastructure.models import User
from vulnagent.infrastructure.security_tools import tool_status

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/init-status")
async def init_status():
    async with SessionLocal() as db:
        initialized = (await db.scalar(select(func.count(User.id)))) > 0
    return {"initialized": initialized}


@router.post("/init", response_model=CurrentUser)
async def init(body: InitRequest):
    try:
        user = await initialize_system(body.username, body.password, body.bootstrap_token)
        return CurrentUser(id=user.id, username=user.username, role=user.role)
    except ApplicationError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc


@router.post("/login", response_model=CurrentUser)
async def login(body: LoginRequest, response: Response):
    try:
        user = await authenticate(body.username, body.password)
    except ApplicationError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc
    token, _ = await create_session(user.id)
    response.set_cookie("session_id", token, httponly=True, secure=get_settings().cookie_secure,
                        samesite="lax", max_age=get_settings().session_ttl_seconds, path="/")
    return CurrentUser(id=user.id, username=user.username, role=user.role)


@router.post("/logout")
async def logout(response: Response, session_id: str = Cookie(default="")):
    await revoke_session(session_id)
    response.delete_cookie("session_id", path="/")
    return {"status": "success"}


@router.get("/me", response_model=CurrentUser)
async def me(user: User = Depends(current_user)):
    return CurrentUser(id=user.id, username=user.username, role=user.role)


@router.get("/tools")
async def tools(user: User = Depends(current_user)):
    return tool_status()


@router.get("/users", response_model=list[UserOut])
async def users(user: User = Depends(current_user)):
    try:
        return await services.list_users(user)
    except ApplicationError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc


@router.post("/users", response_model=UserOut, status_code=201)
async def add_user(body: UserCreate, user: User = Depends(current_user)):
    try:
        return await services.create_user(user, body)
    except ApplicationError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc


@router.patch("/users/{user_id}/status", response_model=UserOut)
async def change_user_status(user_id: int, body: UserStatusUpdate,
                             user: User = Depends(current_user)):
    try:
        return await services.update_user_status(user, user_id, body.status)
    except ApplicationError as exc:
        raise HTTPException(exc.status_code, exc.message) from exc
