from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from sqlalchemy import select

from vulnagent.config import get_settings
from vulnagent.infrastructure.database import SessionLocal
from vulnagent.infrastructure.models import User, UserSession

password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except Exception:
        return False


async def create_session(user_id: int) -> tuple[str, datetime]:
    token = secrets.token_urlsafe(48)
    expires_at = datetime.now(UTC) + timedelta(seconds=get_settings().session_ttl_seconds)
    async with SessionLocal() as db:
        db.add(UserSession(user_id=user_id, token_hash=hashlib.sha256(token.encode()).hexdigest(),
                           expires_at=expires_at))
        await db.commit()
    return token, expires_at


async def resolve_session(token: str) -> User | None:
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    async with SessionLocal() as db:
        session = await db.scalar(select(UserSession).where(UserSession.token_hash == token_hash))
        if session is None or session.revoked_at is not None:
            return None
        expires = session.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if expires <= datetime.now(UTC):
            return None
        return await db.get(User, session.user_id)


async def revoke_session(token: str) -> None:
    if not token:
        return
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    async with SessionLocal() as db:
        session = await db.scalar(select(UserSession).where(UserSession.token_hash == token_hash))
        if session:
            session.revoked_at = datetime.now(UTC)
            await db.commit()
