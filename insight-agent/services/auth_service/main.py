from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

load_dotenv()

app = FastAPI(title="Insight Authentication Service")

TOKEN_TTL_SECONDS = int(os.getenv("AUTH_TOKEN_TTL_SECONDS", "28800"))
TOKEN_SECRET = os.getenv("AUTH_TOKEN_SECRET", "insight-local-development-secret-change-me")
COOKIE_SECURE = os.getenv("AUTH_COOKIE_SECURE", "false").lower() == "true"


@dataclass(frozen=True)
class LocalAccount:
    sub: str
    username: str
    password: str
    display_name: str
    role: str


def _accounts() -> dict[str, LocalAccount]:
    accounts = (
        LocalAccount(
            # 默认沿用早期免认证模式的外部用户 ID，升级后历史会话不会丢失。
            sub=os.getenv("AUTH_ADMIN_SUB", "1"),
            username=os.getenv("AUTH_ADMIN_USERNAME", "admin"),
            password=os.getenv("AUTH_ADMIN_PASSWORD", "Admin.123456"),
            display_name=os.getenv("AUTH_ADMIN_DISPLAY_NAME", "系统管理员"),
            role="system_admin",
        ),
        LocalAccount(
            sub=os.getenv("AUTH_ANALYST_SUB", "local-analyst"),
            username=os.getenv("AUTH_ANALYST_USERNAME", "analyst"),
            password=os.getenv("AUTH_ANALYST_PASSWORD", "Analyst.123456"),
            display_name=os.getenv("AUTH_ANALYST_DISPLAY_NAME", "业务分析员"),
            role="analysis_user",
        ),
    )
    return {account.username: account for account in accounts}


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _issue_token(account: LocalAccount) -> str:
    now = int(time.time())
    payload = {
        "sub": account.sub,
        "username": account.username,
        "display_name": account.display_name,
        "role": account.role,
        "iat": now,
        "exp": now + TOKEN_TTL_SECONDS,
    }
    encoded = _b64encode(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode())
    signature = hmac.new(TOKEN_SECRET.encode(), encoded.encode(), hashlib.sha256).digest()
    return f"{encoded}.{_b64encode(signature)}"


def _verify_token(token: str) -> dict | None:
    try:
        encoded, supplied_signature = token.split(".", 1)
        expected = hmac.new(TOKEN_SECRET.encode(), encoded.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(_b64decode(supplied_signature), expected):
            return None
        payload = json.loads(_b64decode(encoded))
        if int(payload.get("exp", 0)) <= int(time.time()):
            return None
        return payload
    except (ValueError, TypeError, json.JSONDecodeError):
        return None


def _public_user(account: LocalAccount | dict) -> dict:
    return {
        "sub": account.sub if isinstance(account, LocalAccount) else account["sub"],
        "username": account.username if isinstance(account, LocalAccount) else account["username"],
        "display_name": account.display_name if isinstance(account, LocalAccount) else account["display_name"],
        "role": account.role if isinstance(account, LocalAccount) else account["role"],
    }


@app.post("/api/login")
async def login(body: LoginRequest):
    account = _accounts().get(body.username.strip())
    valid = account is not None and hmac.compare_digest(account.password, body.password)
    if not valid:
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    response = JSONResponse({"user": _public_user(account), "expires_in": TOKEN_TTL_SECONDS})
    response.set_cookie(
        "access_token",
        _issue_token(account),
        max_age=TOKEN_TTL_SECONDS,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    return response


@app.post("/api/logout")
async def logout():
    response = JSONResponse({"status": "success"})
    response.delete_cookie("access_token", path="/", samesite="lax", secure=COOKIE_SECURE)
    return response


@app.post("/api/introspection")
async def introspection(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        return {"active": False}
    payload = _verify_token(authorization.removeprefix("Bearer ").strip())
    return {"active": False} if payload is None else {"active": True, **_public_user(payload)}


@app.get("/api/me")
async def me(request: Request):
    token = request.cookies.get("access_token", "")
    payload = _verify_token(token)
    if payload is None:
        raise HTTPException(status_code=401, detail="未登录或登录已过期")
    return _public_user(payload)


@app.get("/health")
async def health():
    using_default_secret = TOKEN_SECRET == "insight-local-development-secret-change-me"
    return {"status": "healthy", "using_default_secret": using_default_secret}
