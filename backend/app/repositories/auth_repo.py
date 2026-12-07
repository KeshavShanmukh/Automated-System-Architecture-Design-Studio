"""Authentication, RBAC, passkey, session, and login attempt repository."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.base import utcnow
from app.models.auth import (
    LoginAttempt,
    Passkey,
    PasswordResetToken,
    Role,
    RolePermission,
    Session,
    User,
    UserRole,
    WebAuthnChallenge,
)


class AuthRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def count_users(self) -> int:
        res = await self.session.execute(select(func.count(User.id)))
        return int(res.scalar_one())

    async def get_user_by_id(self, user_id: str) -> User | None:
        stmt = (
            select(User)
            .where(User.id == user_id)
            .options(
                selectinload(User.user_roles)
                .selectinload(UserRole.role)
                .selectinload(Role.role_permissions)
                .selectinload(RolePermission.permission)
            )
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_user_by_identifier(self, identifier: str) -> User | None:
        norm = identifier.strip().lower()
        stmt = (
            select(User)
            .where(or_(func.lower(User.email) == norm, func.lower(User.username) == norm))
            .options(
                selectinload(User.user_roles)
                .selectinload(UserRole.role)
                .selectinload(Role.role_permissions)
                .selectinload(RolePermission.permission)
            )
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_role_by_name(self, name: str) -> Role | None:
        return (await self.session.execute(select(Role).where(Role.name == name))).scalar_one_or_none()

    async def list_roles(self) -> Sequence[Role]:
        return (await self.session.execute(select(Role).order_by(Role.name))).scalars().all()

    async def list_users(self, limit: int = 100, offset: int = 0) -> Sequence[User]:
        stmt = (
            select(User)
            .options(selectinload(User.user_roles).selectinload(UserRole.role))
            .order_by(User.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def get_session_by_token_hash(self, token_hash: str) -> Session | None:
        stmt = select(Session).where(
            Session.token_hash == token_hash,
            Session.revoked_at.is_(None),
            Session.expires_at > utcnow(),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_user_sessions(self, user_id: str) -> Sequence[Session]:
        stmt = (
            select(Session)
            .where(Session.user_id == user_id, Session.revoked_at.is_(None), Session.expires_at > utcnow())
            .order_by(Session.created_at.desc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def list_user_passkeys(self, user_id: str, include_revoked: bool = False) -> Sequence[Passkey]:
        stmt = select(Passkey).where(Passkey.user_id == user_id)
        if not include_revoked:
            stmt = stmt.where(Passkey.revoked_at.is_(None))
        stmt = stmt.order_by(Passkey.created_at.desc())
        return (await self.session.execute(stmt)).scalars().all()

    async def get_passkey_by_credential_id(self, credential_id: str) -> Passkey | None:
        stmt = select(Passkey).where(Passkey.credential_id == credential_id, Passkey.revoked_at.is_(None))
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_passkey_by_id(self, passkey_id: str, user_id: str) -> Passkey | None:
        stmt = select(Passkey).where(Passkey.id == passkey_id, Passkey.user_id == user_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_valid_challenge(self, challenge: str, ceremony: str) -> WebAuthnChallenge | None:
        stmt = select(WebAuthnChallenge).where(
            WebAuthnChallenge.challenge == challenge,
            WebAuthnChallenge.ceremony == ceremony,
            WebAuthnChallenge.consumed_at.is_(None),
            WebAuthnChallenge.expires_at > utcnow(),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_login_history(self, user_id: str, limit: int = 30) -> Sequence[LoginAttempt]:
        stmt = (
            select(LoginAttempt)
            .where(LoginAttempt.user_id == user_id)
            .order_by(LoginAttempt.created_at.desc())
            .limit(limit)
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def get_reset_token(self, token_hash: str) -> PasswordResetToken | None:
        stmt = select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > utcnow(),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_pending_reset_requests(self) -> Sequence[PasswordResetToken]:
        stmt = (
            select(PasswordResetToken)
            .where(PasswordResetToken.status == "pending", PasswordResetToken.expires_at > utcnow())
            .order_by(PasswordResetToken.created_at.desc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def cleanup_expired_challenges(self, before: datetime) -> None:
        stmt = select(WebAuthnChallenge).where(WebAuthnChallenge.expires_at < before)
        for row in (await self.session.execute(stmt)).scalars().all():
            await self.session.delete(row)
