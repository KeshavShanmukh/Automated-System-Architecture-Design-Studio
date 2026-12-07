"""RFC 6238 TOTP MFA provisioning, QR code generation, and backup code management."""

from __future__ import annotations

import base64
import io
import secrets

import pyotp
import qrcode

from app.core.config import get_settings
from app.security.crypto import hash_token


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def build_totp_uri(secret: str, account_name: str) -> str:
    settings = get_settings()
    return pyotp.TOTP(secret).provisioning_uri(name=account_name, issuer_name=settings.app_name)


def render_qr_data_url(provisioning_uri: str) -> str:
    img = qrcode.make(provisioning_uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def verify_totp_code(secret: str, code: str) -> bool:
    cleaned = code.strip().replace(" ", "")
    if not cleaned.isdigit() or len(cleaned) != 6:
        return False
    return bool(pyotp.TOTP(secret).verify(cleaned, valid_window=1))


def generate_backup_codes(count: int = 8) -> tuple[list[str], list[str]]:
    raw_codes = [f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}" for _ in range(count)]
    hashed_codes = [hash_token(code) for code in raw_codes]
    return raw_codes, hashed_codes


def consume_backup_code(code: str, stored_hashes: list[str]) -> tuple[bool, list[str]]:
    candidate_hash = hash_token(code.strip().upper())
    if candidate_hash in stored_hashes:
        remaining = [h for h in stored_hashes if h != candidate_hash]
        return True, remaining
    return False, stored_hashes
