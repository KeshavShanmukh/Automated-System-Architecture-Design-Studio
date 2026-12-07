"""Standards-based FIDO2 / WebAuthn passkey ceremony wrapper (100% local, zero external APIs)."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass

import webauthn
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ValidationDomainError


@dataclass(frozen=True)
class VerifiedRegistration:
    credential_id_b64: str
    public_key: bytes
    sign_count: int
    aaguid: str


@dataclass(frozen=True)
class VerifiedAuthentication:
    new_sign_count: int


def build_registration_options(
    user_id: str,
    username: str,
    display_name: str,
    existing_credential_ids_b64: Iterable[str],
) -> tuple[dict, str]:
    settings = get_settings()
    exclude_creds = [
        PublicKeyCredentialDescriptor(id=base64url_to_bytes(cid))
        for cid in existing_credential_ids_b64
    ]
    options = webauthn.generate_registration_options(
        rp_id=settings.webauthn_rp_id,
        rp_name=settings.webauthn_rp_name,
        user_id=user_id.encode("utf-8"),
        user_name=username,
        user_display_name=display_name,
        exclude_credentials=exclude_creds,
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.PREFERRED,
        ),
    )
    options_dict = json.loads(webauthn.options_to_json(options))
    challenge_b64 = bytes_to_base64url(options.challenge)
    return options_dict, challenge_b64


def verify_registration(credential_payload: dict, expected_challenge_b64: str) -> VerifiedRegistration:
    settings = get_settings()
    try:
        verified = webauthn.verify_registration_response(
            credential=credential_payload,
            expected_challenge=base64url_to_bytes(expected_challenge_b64),
            expected_origin=settings.webauthn_origin,
            expected_rp_id=settings.webauthn_rp_id,
            require_user_verification=False,
        )
    except Exception as exc:
        raise ValidationDomainError(
            f"Passkey registration verification failed: {exc}",
            code="WEBAUTHN_REG_FAILED",
        ) from exc

    return VerifiedRegistration(
        credential_id_b64=bytes_to_base64url(verified.credential_id),
        public_key=verified.credential_public_key,
        sign_count=verified.sign_count,
        aaguid=str(verified.aaguid),
    )


def build_authentication_options(allow_credential_ids_b64: Iterable[str]) -> tuple[dict, str]:
    settings = get_settings()
    allow_creds = [
        PublicKeyCredentialDescriptor(id=base64url_to_bytes(cid))
        for cid in allow_credential_ids_b64
    ]
    options = webauthn.generate_authentication_options(
        rp_id=settings.webauthn_rp_id,
        allow_credentials=allow_creds,
        user_verification=UserVerificationRequirement.PREFERRED,
    )
    options_dict = json.loads(webauthn.options_to_json(options))
    challenge_b64 = bytes_to_base64url(options.challenge)
    return options_dict, challenge_b64


def verify_authentication(
    credential_payload: dict,
    expected_challenge_b64: str,
    credential_public_key: bytes,
    current_sign_count: int,
) -> VerifiedAuthentication:
    settings = get_settings()
    try:
        verified = webauthn.verify_authentication_response(
            credential=credential_payload,
            expected_challenge=base64url_to_bytes(expected_challenge_b64),
            expected_origin=settings.webauthn_origin,
            expected_rp_id=settings.webauthn_rp_id,
            credential_public_key=credential_public_key,
            credential_current_sign_count=current_sign_count,
            require_user_verification=False,
        )
    except Exception as exc:
        raise AuthenticationError(
            f"Passkey authentication failed: {exc}",
            code="WEBAUTHN_AUTH_FAILED",
        ) from exc

    return VerifiedAuthentication(new_sign_count=verified.new_sign_count)
