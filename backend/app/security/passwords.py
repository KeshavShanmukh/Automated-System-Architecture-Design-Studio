"""Argon2id password hashing and enterprise password strength policy enforcement."""

from __future__ import annotations

import re
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings

_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4, hash_len=32, salt_len=16)

COMMON_WEAK_PASSWORDS = {
    "password",
    "password123",
    "123456789012",
    "qwertyuiop12",
    "admin123456",
    "letmein12345",
    "welcome12345",
    "changeme1234",
    "administrator",
    "architecture1",
}


@dataclass(frozen=True)
class PasswordValidationResult:
    valid: bool
    score: int  # 0..100
    errors: list[str]


def hash_password(plain_password: str) -> str:
    return _hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> tuple[bool, bool]:
    """Verify password and return (is_valid, needs_rehash)."""
    try:
        valid = _hasher.verify(password_hash, plain_password)
        return valid, _hasher.check_needs_rehash(password_hash)
    except (VerifyMismatchError, InvalidHashError):
        return False, False


def validate_password_strength(password: str, username: str = "", email: str = "") -> PasswordValidationResult:
    settings = get_settings()
    errors: list[str] = []
    score = 0

    if len(password) < settings.password_min_length:
        errors.append(f"Password must be at least {settings.password_min_length} characters long.")
    else:
        score += 30
        if len(password) >= 16:
            score += 10

    if re.search(r"[A-Z]", password):
        score += 15
    else:
        errors.append("Password must include at least one uppercase letter.")

    if re.search(r"[a-z]", password):
        score += 15
    else:
        errors.append("Password must include at least one lowercase letter.")

    if re.search(r"\d", password):
        score += 15
    else:
        errors.append("Password must include at least one digit.")

    if re.search(r"[^A-Za-z0-9]", password):
        score += 15
    else:
        errors.append("Password must include at least one special character.")

    lowered = password.lower()
    if lowered in COMMON_WEAK_PASSWORDS:
        errors.append("Password is too common and easily guessed.")
        score = min(score, 20)

    if username and len(username) >= 3 and username.lower() in lowered:
        errors.append("Password must not contain your username.")
        score = max(0, score - 25)

    local_email = email.split("@")[0].lower() if "@" in email else ""
    if local_email and len(local_email) >= 3 and local_email in lowered:
        errors.append("Password must not contain your email address.")
        score = max(0, score - 25)

    return PasswordValidationResult(valid=len(errors) == 0, score=min(100, score), errors=errors)
