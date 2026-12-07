"""FastAPI authentication and RBAC authorization dependencies."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.db.session import get_db
from app.models.auth import User
from app.repositories.auth_repo import AuthRepository
from app.security.crypto import hash_token
from app.services.auth_service import extract_roles_and_permissions


@dataclass
class CurrentContext:
    user: User
    session_id: str
    roles: list[str]
    permissions: list[str]

    @property
    def is_admin(self) -> bool:
        return "super_admin" in self.roles or "admin" in self.roles


async def get_current_context(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> CurrentContext:
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise AuthenticationError("Authentication session cookie missing.")

    repo = AuthRepository(db)
    sess = await repo.get_session_by_token_hash(hash_token(raw_token))
    if not sess:
        raise AuthenticationError("Session expired or revoked.")

    user = await repo.get_user_by_id(sess.user_id)
    if not user or not user.is_active:
        raise AuthenticationError("Account is inactive or not found.")

    roles, perms = extract_roles_and_permissions(user)
    return CurrentContext(user=user, session_id=sess.id, roles=roles, permissions=perms)


def require_permissions(*required: str):
    async def _guard(ctx: CurrentContext = Depends(get_current_context)) -> CurrentContext:
        if "super_admin" in ctx.roles:
            return ctx
        missing = [p for p in required if p not in ctx.permissions]
        if missing:
            raise AuthorizationError(f"Missing required permissions: {', '.join(missing)}")
        return ctx

    return _guard


def require_roles(*allowed_roles: str):
    async def _guard(ctx: CurrentContext = Depends(get_current_context)) -> CurrentContext:
        if not any(r in ctx.roles for r in allowed_roles):
            raise AuthorizationError(f"Requires one of roles: {', '.join(allowed_roles)}")
        return ctx

    return _guard
