from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

import httpx
from redis.asyncio import Redis
from sqlalchemy import select

from app.application.errors import AuthError
from app.infrastructure.config import get_settings
from app.infrastructure.database import SessionLocal
from app.infrastructure.models import User
from app.schemas import CurrentUser


class RedisTokenGateway:
    def __init__(self) -> None:
        self._redis: Redis | None = None
        self._memory: dict[str, tuple[int, datetime]] = {}

    async def _client(self) -> Redis | None:
        if self._redis is None:
            try:
                client = Redis.from_url(get_settings().redis_url, decode_responses=True)
                await client.ping()
                self._redis = client
            except Exception:
                return None
        return self._redis

    async def create(self, user_id: int, ttl: int) -> str:
        token = secrets.token_urlsafe(32)
        client = await self._client()
        if client:
            await client.setex(f"ws-token:{token}", ttl, str(user_id))
        else:
            self._memory[token] = (user_id, datetime.now(timezone.utc) + timedelta(seconds=ttl))
        return token

    async def consume(self, token: str) -> int | None:
        client = await self._client()
        if client:
            value = await client.getdel(f"ws-token:{token}")
            return int(value) if value else None
        value = self._memory.pop(token, None)
        if not value or value[1] < datetime.now(timezone.utc):
            return None
        return value[0]

    async def close(self) -> None:
        if self._redis:
            await self._redis.aclose()


class SqlIdentityGateway:
    @staticmethod
    async def _sync_user(external_id: str, username: str, display_name: str,
                         role: str) -> CurrentUser:
        async with SessionLocal() as db:
            user = await db.scalar(select(User).where(User.external_user_id == external_id))
            if user is None:
                user = User(external_user_id=external_id, username=username,
                            display_name=display_name, role=role)
                db.add(user)
            else:
                user.username, user.display_name, user.role = username, display_name, role
            await db.commit()
            await db.refresh(user)
            return CurrentUser(id=user.id, external_user_id=user.external_user_id,
                               username=user.username, display_name=user.display_name,
                               role=user.role)

    async def authenticate(self, authorization: str) -> CurrentUser:
        settings = get_settings()
        if settings.auth.disabled:
            return await self._sync_user(str(settings.auth.demo_user_id), settings.auth.demo_username,
                                         settings.auth.demo_username, settings.auth.demo_role)
        if not authorization.startswith("Bearer "):
            raise AuthError("缺少访问令牌")
        try:
            async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
                response = await client.post(
                    settings.auth.base_url.rstrip("/") + settings.auth.introspection_path,
                    headers={"Authorization": authorization},
                )
                response.raise_for_status()
                payload = response.json()
        except httpx.HTTPError as exc:
            raise AuthError("认证服务不可用") from exc
        if not payload.get("active"):
            raise AuthError("访问令牌无效")
        external_id = str(payload.get("sub", ""))
        if not external_id:
            raise AuthError("认证响应缺少用户标识")
        return await self._sync_user(
            external_id, payload.get("username", external_id),
            payload.get("display_name", payload.get("username", external_id)),
            payload.get("role", "analysis_user"),
        )
