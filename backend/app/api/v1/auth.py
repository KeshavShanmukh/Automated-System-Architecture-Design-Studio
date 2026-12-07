"""Authentication, TOTP MFA, WebAuthn Passkeys, and Session API router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, get_current_context
from app.core.config import get_settings
from app.db.session import get_db
from app.repositories.auth_repo import AuthRepository
from app.schemas.auth import (
    AuthResponse,
    LoginAttemptOut,
    LoginRequest,
    PasskeyLoginOptionsRequest,
    PasskeyLoginVerifyRequest,
    PasskeyOut,
    PasskeyRegisterOptionsRequest,
    PasskeyRegisterVerifyRequest,
    PasskeyRenameRequest,
    PasswordChangeRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    SessionOut,
    TotpVerifyRequest,
    UserOut,
)
from app.security.crypto import hash_token
from app.security.sanitizer import sanitize_text
from app.services.auth_service import AuthService, extract_roles_and_permissions

router = APIRouter(prefix="/auth", tags=["Authentication & Passkeys"])


def _to_user_out(user) -> UserOut:
    roles, perms = extract_roles_and_permissions(user)
    return UserOut(
        id=user.id,
        email=user.email,
        username=user.username,
        full_name=user.full_name,
        is_active=user.is_active,
        totp_enabled=user.totp_enabled,
        roles=roles,
        permissions=perms,
        created_at=user.created_at,
    )


def _set_auth_cookies(response: Response, raw_session: str, raw_csrf: str) -> None:
    settings = get_settings()
    max_age = settings.session_ttl_minutes * 60
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key="asads_csrf",
        value=raw_csrf,
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age,
        path="/",
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, request: Request, db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    ip = request.client.host if request.client else ""
    user = await svc.register_user(payload.email, payload.username, payload.password, payload.full_name, ip)
    return _to_user_out(user)


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    svc = AuthService(db)
    ip = request.client.host if request.client else ""
    ua = request.headers.get("user-agent", "")
    user, raw_session, raw_csrf = await svc.authenticate_password(
        payload.identifier, payload.password, payload.totp_code, ip, ua
    )
    _set_auth_cookies(response, raw_session, raw_csrf)
    return AuthResponse(user=_to_user_out(user), csrf_token=raw_csrf)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name, "")
    ip = request.client.host if request.client else ""
    await AuthService(db).logout(raw_token, ctx.user.id, ip)
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie("asads_csrf", path="/")


@router.get("/me", response_model=UserOut)
async def me(ctx: CurrentContext = Depends(get_current_context)):
    return _to_user_out(ctx.user)


@router.patch("/me/profile", response_model=UserOut)
async def update_profile(
    payload: ProfileUpdateRequest,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    ctx.user.full_name = sanitize_text(payload.full_name, 150)
    await db.commit()
    return _to_user_out(ctx.user)


@router.post("/password/change", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    ip = request.client.host if request.client else ""
    await AuthService(db).change_password(ctx.user, payload.current_password, payload.new_password, ip)


@router.post("/password/reset-request")
async def reset_request(payload: PasswordResetRequest, db: AsyncSession = Depends(get_db)):
    return await AuthService(db).request_password_reset(payload.identifier)


@router.post("/password/reset-confirm", status_code=status.HTTP_204_NO_CONTENT)
async def reset_confirm(payload: PasswordResetConfirmRequest, db: AsyncSession = Depends(get_db)):
    await AuthService(db).confirm_password_reset(payload.token, payload.new_password)


# --- TOTP MFA ---
@router.post("/totp/setup")
async def totp_setup(ctx: CurrentContext = Depends(get_current_context), db: AsyncSession = Depends(get_db)):
    return await AuthService(db).setup_totp(ctx.user)


@router.post("/totp/verify", status_code=status.HTTP_204_NO_CONTENT)
async def totp_verify(
    payload: TotpVerifyRequest,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    await AuthService(db).enable_totp(ctx.user, payload.code)


@router.post("/totp/disable", status_code=status.HTTP_204_NO_CONTENT)
async def totp_disable(
    payload: TotpVerifyRequest,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    await AuthService(db).disable_totp(ctx.user, payload.code)


# --- WebAuthn Passkeys ---
@router.post("/passkeys/register/options")
async def passkey_register_options(
    _payload: PasskeyRegisterOptionsRequest,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    return await AuthService(db).begin_passkey_registration(ctx.user)


@router.post("/passkeys/register/verify", response_model=PasskeyOut, status_code=status.HTTP_201_CREATED)
async def passkey_register_verify(
    payload: PasskeyRegisterVerifyRequest,
    request: Request,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    ip = request.client.host if request.client else ""
    pk = await AuthService(db).finish_passkey_registration(
        ctx.user, payload.name, payload.challenge, payload.credential, ip
    )
    return PasskeyOut(
        id=pk.id,
        name=pk.name,
        transports=pk.transports,
        aaguid=pk.aaguid,
        sign_count=pk.sign_count,
        last_used_at=pk.last_used_at,
        created_at=pk.created_at,
        revoked_at=pk.revoked_at,
    )


@router.post("/passkeys/login/options")
async def passkey_login_options(payload: PasskeyLoginOptionsRequest, db: AsyncSession = Depends(get_db)):
    return await AuthService(db).begin_passkey_login(payload.identifier)


@router.post("/passkeys/login/verify", response_model=AuthResponse)
async def passkey_login_verify(
    payload: PasskeyLoginVerifyRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    ip = request.client.host if request.client else ""
    ua = request.headers.get("user-agent", "")
    user, raw_session, raw_csrf = await AuthService(db).finish_passkey_login(
        payload.challenge, payload.credential, ip, ua
    )
    _set_auth_cookies(response, raw_session, raw_csrf)
    return AuthResponse(user=_to_user_out(user), csrf_token=raw_csrf)


@router.get("/passkeys", response_model=list[PasskeyOut])
async def list_passkeys(ctx: CurrentContext = Depends(get_current_context), db: AsyncSession = Depends(get_db)):
    items = await AuthRepository(db).list_user_passkeys(ctx.user.id, include_revoked=True)
    return [
        PasskeyOut(
            id=pk.id,
            name=pk.name,
            transports=pk.transports,
            aaguid=pk.aaguid,
            sign_count=pk.sign_count,
            last_used_at=pk.last_used_at,
            created_at=pk.created_at,
            revoked_at=pk.revoked_at,
        )
        for pk in items
    ]


@router.patch("/passkeys/{passkey_id}", response_model=PasskeyOut)
async def rename_passkey(
    passkey_id: str,
    payload: PasskeyRenameRequest,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    pk = await AuthService(db).rename_passkey(passkey_id, ctx.user, payload.name)
    return PasskeyOut(
        id=pk.id,
        name=pk.name,
        transports=pk.transports,
        aaguid=pk.aaguid,
        sign_count=pk.sign_count,
        last_used_at=pk.last_used_at,
        created_at=pk.created_at,
        revoked_at=pk.revoked_at,
    )


@router.delete("/passkeys/{passkey_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_passkey(
    passkey_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    await AuthService(db).revoke_passkey(passkey_id, ctx.user)


# --- Sessions & Login History ---
@router.get("/sessions", response_model=list[SessionOut])
async def list_sessions(
    request: Request,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    cur_hash = hash_token(request.cookies.get(settings.session_cookie_name, ""))
    rows = await AuthRepository(db).list_user_sessions(ctx.user.id)
    return [
        SessionOut(
            id=s.id,
            ip_address=s.ip_address,
            user_agent=s.user_agent,
            created_at=s.created_at,
            expires_at=s.expires_at,
            is_current=(s.token_hash == cur_hash),
        )
        for s in rows
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(
    session_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    await AuthService(db).revoke_session(session_id, ctx.user.id)


@router.get("/login-history", response_model=list[LoginAttemptOut])
async def login_history(ctx: CurrentContext = Depends(get_current_context), db: AsyncSession = Depends(get_db)):
    rows = await AuthRepository(db).list_login_history(ctx.user.id)
    return [
        LoginAttemptOut(
            id=r.id,
            identifier=r.identifier,
            auth_method=r.auth_method,
            success=r.success,
            failure_reason=r.failure_reason,
            ip_address=r.ip_address,
            created_at=r.created_at,
        )
        for r in rows
    ]
