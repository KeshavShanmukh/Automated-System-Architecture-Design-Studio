"""Identity, authentication, TOTP MFA, WebAuthn passkey, session, and recovery service."""

from __future__ import annotations

import smtplib
from datetime import UTC, timedelta
from email.message import EmailMessage

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ConflictError, NotFoundError, ValidationDomainError
from app.db.base import utcnow
from app.models.auth import (
    LoginAttempt,
    Passkey,
    PasswordResetToken,
    Session,
    User,
    UserRole,
    WebAuthnChallenge,
)
from app.repositories.auth_repo import AuthRepository
from app.security.crypto import decrypt_field, encrypt_field, generate_secure_token, hash_token
from app.security.passwords import hash_password, validate_password_strength, verify_password
from app.security.sanitizer import sanitize_text
from app.security.totp import (
    build_totp_uri,
    consume_backup_code,
    generate_backup_codes,
    generate_totp_secret,
    render_qr_data_url,
    verify_totp_code,
)
from app.security.webauthn_service import (
    build_authentication_options,
    build_registration_options,
    verify_authentication,
    verify_registration,
)
from app.services.audit_service import AuditService


def extract_roles_and_permissions(user: User) -> tuple[list[str], list[str]]:
    roles: list[str] = []
    perms: set[str] = set()
    for ur in user.user_roles:
        if ur.role:
            roles.append(ur.role.name)
            for rp in ur.role.role_permissions:
                if rp.permission:
                    perms.add(rp.permission.code)
    return sorted(set(roles)), sorted(perms)


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = AuthRepository(session)
        self.audit = AuditService(session)
        self.settings = get_settings()

    async def register_user(
        self,
        email: str,
        username: str,
        password: str,
        full_name: str,
        ip_address: str = "",
    ) -> User:
        norm_email = email.strip().lower()
        norm_username = username.strip()
        clean_name = sanitize_text(full_name, 150)

        if await self.repo.get_user_by_identifier(norm_email):
            raise ConflictError("An account with that email already exists.", code="EMAIL_EXISTS")
        if await self.repo.get_user_by_identifier(norm_username):
            raise ConflictError("That username is already taken.", code="USERNAME_EXISTS")

        pw_check = validate_password_strength(password, username=norm_username, email=norm_email)
        if not pw_check.valid:
            raise ValidationDomainError(
                "Password does not meet security requirements.",
                code="WEAK_PASSWORD",
                details={"errors": pw_check.errors, "score": pw_check.score},
            )

        total_users = await self.repo.count_users()
        default_role_name = "super_admin" if total_users == 0 else "software_architect"
        role = await self.repo.get_role_by_name(default_role_name)
        if not role:
            raise ValidationDomainError("System roles have not been initialized.", code="ROLES_MISSING")

        user = User(
            email=norm_email,
            username=norm_username,
            password_hash=hash_password(password),
            full_name=clean_name,
            is_active=True,
            is_verified=True,
        )
        self.session.add(user)
        await self.session.flush()

        self.session.add(UserRole(user_id=user.id, role_id=role.id))
        await self.audit.log(
            action="user.registered",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            ip_address=ip_address,
            details={"assigned_role": default_role_name},
        )
        await self.session.commit()
        loaded = await self.repo.get_user_by_id(user.id)
        assert loaded is not None
        return loaded

    async def _create_session(self, user_id: str, ip_address: str, user_agent: str) -> tuple[Session, str, str]:
        raw_session_token = generate_secure_token(32)
        raw_csrf_token = generate_secure_token(24)
        expires = utcnow() + timedelta(minutes=self.settings.session_ttl_minutes)
        sess = Session(
            user_id=user_id,
            token_hash=hash_token(raw_session_token),
            csrf_token_hash=hash_token(raw_csrf_token),
            ip_address=ip_address[:64],
            user_agent=user_agent[:512],
            expires_at=expires,
        )
        self.session.add(sess)
        await self.session.flush()
        return sess, raw_session_token, raw_csrf_token

    async def _record_attempt(
        self,
        user_id: str | None,
        identifier: str,
        auth_method: str,
        success: bool,
        failure_reason: str = "",
        ip_address: str = "",
        user_agent: str = "",
    ) -> None:
        self.session.add(
            LoginAttempt(
                user_id=user_id,
                identifier=identifier[:255],
                auth_method=auth_method,
                success=success,
                failure_reason=failure_reason[:255],
                ip_address=ip_address[:64],
                user_agent=user_agent[:512],
            )
        )

    async def authenticate_password(
        self,
        identifier: str,
        password: str,
        totp_code: str | None,
        ip_address: str = "",
        user_agent: str = "",
    ) -> tuple[User, str, str]:
        user = await self.repo.get_user_by_identifier(identifier)
        if not user:
            await self._record_attempt(None, identifier, "password", False, "unknown_user", ip_address, user_agent)
            await self.session.commit()
            raise AuthenticationError("Invalid credentials.", code="INVALID_CREDENTIALS")

        if not user.is_active:
            await self._record_attempt(user.id, identifier, "password", False, "account_disabled", ip_address, user_agent)
            await self.session.commit()
            raise AuthenticationError("Account is disabled. Contact an administrator.", code="ACCOUNT_DISABLED")

        now = utcnow()
        if user.locked_until:
            locked_until = user.locked_until if user.locked_until.tzinfo else user.locked_until.replace(tzinfo=UTC)
            if locked_until > now:
                await self._record_attempt(user.id, identifier, "password", False, "account_locked", ip_address, user_agent)
                await self.session.commit()
                raise AuthenticationError(
                    "Account temporarily locked due to repeated failed attempts.",
                    code="ACCOUNT_LOCKED",
                )

        valid, needs_rehash = verify_password(password, user.password_hash)
        if not valid:
            user.failed_attempts += 1
            if user.failed_attempts >= self.settings.max_failed_login_attempts:
                user.locked_until = now + timedelta(minutes=self.settings.account_lockout_minutes)
            await self._record_attempt(user.id, identifier, "password", False, "wrong_password", ip_address, user_agent)
            await self.session.commit()
            raise AuthenticationError("Invalid credentials.", code="INVALID_CREDENTIALS")

        if user.totp_enabled:
            if not totp_code:
                raise AuthenticationError("TOTP multi-factor authentication code required.", code="TOTP_REQUIRED")
            secret = decrypt_field(user.totp_secret_enc or "")
            totp_ok = verify_totp_code(secret, totp_code)
            if not totp_ok:
                backup_ok, remaining = consume_backup_code(totp_code, list(user.totp_backup_codes_hash or []))
                if backup_ok:
                    user.totp_backup_codes_hash = remaining
                else:
                    user.failed_attempts += 1
                    await self._record_attempt(user.id, identifier, "totp", False, "invalid_totp", ip_address, user_agent)
                    await self.session.commit()
                    raise AuthenticationError("Invalid TOTP or backup code.", code="INVALID_TOTP")

        user.failed_attempts = 0
        user.locked_until = None
        if needs_rehash:
            user.password_hash = hash_password(password)

        _, raw_session, raw_csrf = await self._create_session(user.id, ip_address, user_agent)
        await self._record_attempt(user.id, identifier, "password", True, "", ip_address, user_agent)
        await self.audit.log(
            action="auth.login.password",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            ip_address=ip_address,
        )
        await self.session.commit()
        return user, raw_session, raw_csrf

    async def logout(self, raw_session_token: str, user_id: str, ip_address: str = "") -> None:
        sess = await self.repo.get_session_by_token_hash(hash_token(raw_session_token))
        if sess and sess.user_id == user_id:
            sess.revoked_at = utcnow()
            await self.audit.log(
                action="auth.logout",
                resource_type="session",
                resource_id=sess.id,
                actor_user_id=user_id,
                ip_address=ip_address,
            )
            await self.session.commit()

    async def revoke_session(self, session_id: str, user_id: str) -> None:
        sess = await self.session.get(Session, session_id)
        if not sess or sess.user_id != user_id:
            raise NotFoundError("Session")
        sess.revoked_at = utcnow()
        await self.session.commit()

    async def change_password(self, user: User, current_password: str, new_password: str, ip_address: str = "") -> None:
        valid, _ = verify_password(current_password, user.password_hash)
        if not valid:
            raise AuthenticationError("Current password is incorrect.", code="WRONG_CURRENT_PASSWORD")
        pw_check = validate_password_strength(new_password, username=user.username, email=user.email)
        if not pw_check.valid:
            raise ValidationDomainError("Weak password.", code="WEAK_PASSWORD", details={"errors": pw_check.errors})
        user.password_hash = hash_password(new_password)
        await self.audit.log(
            action="auth.password.changed",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            ip_address=ip_address,
        )
        await self.session.commit()

    async def request_password_reset(self, identifier: str) -> dict:
        user = await self.repo.get_user_by_identifier(identifier)
        if not user:
            return {"status": "accepted", "mode": "smtp" if self.settings.smtp_enabled else "admin_approval"}

        raw_token = generate_secure_token(32)
        mode = "smtp" if self.settings.smtp_enabled else "admin_approval"
        reset_rec = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            delivery_mode=mode,
            status="approved" if mode == "smtp" else "pending",
            expires_at=utcnow() + timedelta(minutes=30),
        )
        self.session.add(reset_rec)
        await self.audit.log(
            action="auth.password_reset.requested",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            details={"mode": mode},
        )
        await self.session.commit()

        if mode == "smtp":
            self._send_local_smtp_reset(user.email, raw_token)
            return {"status": "sent", "mode": "smtp"}

        return {
            "status": "pending_admin_approval",
            "mode": "admin_approval",
            "request_id": reset_rec.id,
            "message": "An administrator can approve your recovery request and issue a single-use reset token.",
        }

    def _send_local_smtp_reset(self, recipient: str, raw_token: str) -> None:
        msg = EmailMessage()
        msg["Subject"] = f"{self.settings.app_name} - Password Reset"
        msg["From"] = self.settings.smtp_from
        msg["To"] = recipient
        msg.set_content(f"Use this single-use token to reset your password: {raw_token}")
        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as client:
            if self.settings.smtp_use_tls:
                client.starttls()
            if self.settings.smtp_user:
                client.login(self.settings.smtp_user, self.settings.smtp_password)
            client.send_message(msg)

    async def approve_password_reset(self, request_id: str, admin_user: User) -> dict:
        rec = await self.session.get(PasswordResetToken, request_id)
        if not rec or rec.used_at is not None:
            raise NotFoundError("Password reset request")
        raw_token = generate_secure_token(32)
        rec.token_hash = hash_token(raw_token)
        rec.status = "approved"
        rec.approved_by = admin_user.id
        rec.expires_at = utcnow() + timedelta(minutes=30)
        await self.audit.log(
            action="auth.password_reset.approved",
            resource_type="password_reset",
            resource_id=rec.id,
            actor_user_id=admin_user.id,
            details={"target_user_id": rec.user_id},
        )
        await self.session.commit()
        return {"request_id": rec.id, "reset_token": raw_token, "expires_at": rec.expires_at}

    async def confirm_password_reset(self, raw_token: str, new_password: str) -> None:
        rec = await self.repo.get_reset_token(hash_token(raw_token))
        if not rec or rec.status != "approved":
            raise ValidationDomainError("Invalid, unapproved, or expired reset token.", code="INVALID_RESET_TOKEN")
        user = await self.repo.get_user_by_id(rec.user_id)
        if not user:
            raise NotFoundError("User")
        pw_check = validate_password_strength(new_password, username=user.username, email=user.email)
        if not pw_check.valid:
            raise ValidationDomainError("Weak password.", code="WEAK_PASSWORD", details={"errors": pw_check.errors})

        user.password_hash = hash_password(new_password)
        user.failed_attempts = 0
        user.locked_until = None
        rec.status = "used"
        rec.used_at = utcnow()
        await self.audit.log(
            action="auth.password_reset.completed",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
        )
        await self.session.commit()

    # --- TOTP MFA ---
    async def setup_totp(self, user: User) -> dict:
        secret = generate_totp_secret()
        user.totp_secret_enc = encrypt_field(secret)
        raw_codes, hashed_codes = generate_backup_codes(8)
        user.totp_backup_codes_hash = hashed_codes
        uri = build_totp_uri(secret, user.email)
        qr_data = render_qr_data_url(uri)
        await self.session.commit()
        return {"secret": secret, "provisioning_uri": uri, "qr_data_url": qr_data, "backup_codes": raw_codes}

    async def enable_totp(self, user: User, code: str) -> None:
        if not user.totp_secret_enc:
            raise ValidationDomainError("Initialize TOTP setup first.", code="TOTP_NOT_INITIALIZED")
        secret = decrypt_field(user.totp_secret_enc)
        if not verify_totp_code(secret, code):
            raise ValidationDomainError("Invalid verification code.", code="INVALID_TOTP")
        user.totp_enabled = True
        await self.audit.log(
            action="auth.totp.enabled",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
        )
        await self.session.commit()

    async def disable_totp(self, user: User, code: str) -> None:
        if not user.totp_enabled or not user.totp_secret_enc:
            raise ValidationDomainError("TOTP is not currently enabled.", code="TOTP_NOT_ENABLED")
        secret = decrypt_field(user.totp_secret_enc)
        if not verify_totp_code(secret, code):
            raise ValidationDomainError("Invalid TOTP code.", code="INVALID_TOTP")
        user.totp_enabled = False
        user.totp_secret_enc = None
        user.totp_backup_codes_hash = None
        await self.audit.log(
            action="auth.totp.disabled",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
        )
        await self.session.commit()

    # --- WebAuthn Passkeys ---
    async def begin_passkey_registration(self, user: User) -> dict:
        existing = await self.repo.list_user_passkeys(user.id)
        options, challenge_b64 = build_registration_options(
            user_id=user.id,
            username=user.username,
            display_name=user.full_name,
            existing_credential_ids_b64=[p.credential_id for p in existing],
        )
        self.session.add(
            WebAuthnChallenge(
                user_id=user.id,
                ceremony="register",
                challenge=challenge_b64,
                expires_at=utcnow() + timedelta(seconds=180),
            )
        )
        await self.session.commit()
        return {"options": options, "challenge": challenge_b64}

    async def finish_passkey_registration(
        self, user: User, name: str, challenge_b64: str, credential: dict, ip_address: str = ""
    ) -> Passkey:
        ch = await self.repo.get_valid_challenge(challenge_b64, "register")
        if not ch or ch.user_id != user.id:
            raise ValidationDomainError("Invalid or expired WebAuthn challenge.", code="INVALID_CHALLENGE")
        ch.consumed_at = utcnow()

        verified = verify_registration(credential, challenge_b64)
        if await self.repo.get_passkey_by_credential_id(verified.credential_id_b64):
            raise ConflictError("This passkey is already registered.", code="PASSKEY_EXISTS")

        transports = credential.get("response", {}).get("transports", [])
        if not isinstance(transports, list):
            transports = []

        passkey = Passkey(
            user_id=user.id,
            credential_id=verified.credential_id_b64,
            public_key=verified.public_key,
            sign_count=verified.sign_count,
            transports=[str(t) for t in transports[:6]],
            aaguid=verified.aaguid,
            name=sanitize_text(name, 120) or "Passkey",
        )
        self.session.add(passkey)
        await self.audit.log(
            action="auth.passkey.registered",
            resource_type="passkey",
            resource_id=passkey.id,
            actor_user_id=user.id,
            ip_address=ip_address,
            details={"name": passkey.name},
        )
        await self.session.commit()
        return passkey

    async def begin_passkey_login(self, identifier: str | None) -> dict:
        allow_ids: list[str] = []
        target_user_id: str | None = None
        if identifier and identifier.strip():
            user = await self.repo.get_user_by_identifier(identifier)
            if user:
                target_user_id = user.id
                passkeys = await self.repo.list_user_passkeys(user.id)
                allow_ids = [p.credential_id for p in passkeys]

        options, challenge_b64 = build_authentication_options(allow_ids)
        self.session.add(
            WebAuthnChallenge(
                user_id=target_user_id,
                ceremony="authenticate",
                challenge=challenge_b64,
                expires_at=utcnow() + timedelta(seconds=180),
            )
        )
        await self.session.commit()
        return {"options": options, "challenge": challenge_b64}

    async def finish_passkey_login(
        self, challenge_b64: str, credential: dict, ip_address: str = "", user_agent: str = ""
    ) -> tuple[User, str, str]:
        ch = await self.repo.get_valid_challenge(challenge_b64, "authenticate")
        if not ch:
            raise AuthenticationError("Invalid or expired passkey challenge.", code="INVALID_CHALLENGE")
        ch.consumed_at = utcnow()

        cred_id = credential.get("id") or credential.get("rawId")
        if not cred_id or not isinstance(cred_id, str):
            raise AuthenticationError("Missing credential identifier.", code="MISSING_CREDENTIAL_ID")

        passkey = await self.repo.get_passkey_by_credential_id(cred_id)
        if not passkey:
            await self._record_attempt(None, cred_id[:64], "passkey", False, "unknown_passkey", ip_address, user_agent)
            await self.session.commit()
            raise AuthenticationError("Passkey not recognized or revoked.", code="UNKNOWN_PASSKEY")

        user = await self.repo.get_user_by_id(passkey.user_id)
        if not user or not user.is_active:
            raise AuthenticationError("User account inactive.", code="ACCOUNT_DISABLED")

        verified = verify_authentication(
            credential_payload=credential,
            expected_challenge_b64=challenge_b64,
            credential_public_key=passkey.public_key,
            current_sign_count=passkey.sign_count,
        )
        passkey.sign_count = verified.new_sign_count
        passkey.last_used_at = utcnow()

        _, raw_session, raw_csrf = await self._create_session(user.id, ip_address, user_agent)
        await self._record_attempt(user.id, user.username, "passkey", True, "", ip_address, user_agent)
        await self.audit.log(
            action="auth.login.passkey",
            resource_type="passkey",
            resource_id=passkey.id,
            actor_user_id=user.id,
            ip_address=ip_address,
        )
        await self.session.commit()
        return user, raw_session, raw_csrf

    async def revoke_passkey(self, passkey_id: str, user: User) -> None:
        pk = await self.repo.get_passkey_by_id(passkey_id, user.id)
        if not pk:
            raise NotFoundError("Passkey")
        pk.revoked_at = utcnow()
        await self.audit.log(
            action="auth.passkey.revoked",
            resource_type="passkey",
            resource_id=pk.id,
            actor_user_id=user.id,
        )
        await self.session.commit()

    async def rename_passkey(self, passkey_id: str, user: User, new_name: str) -> Passkey:
        pk = await self.repo.get_passkey_by_id(passkey_id, user.id)
        if not pk:
            raise NotFoundError("Passkey")
        pk.name = sanitize_text(new_name, 120) or pk.name
        await self.session.commit()
        return pk
