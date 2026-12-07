"""Authentication, Argon2id, TOTP MFA, WebAuthn Passkeys, CSRF, and RBAC tests."""

from __future__ import annotations

import hashlib
import json
import os
import struct

import cbor2
import pyotp
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from webauthn.helpers import bytes_to_base64url


def _build_software_passkey_pair():
    private_key = ec.generate_private_key(ec.SECP256R1())
    pub_nums = private_key.public_key().public_numbers()
    x_bytes = pub_nums.x.to_bytes(32, "big")
    y_bytes = pub_nums.y.to_bytes(32, "big")
    cose_key = cbor2.dumps({1: 2, 3: -7, -1: 1, -2: x_bytes, -3: y_bytes})
    cred_id = os.urandom(32)
    return private_key, cred_id, cose_key


def _make_registration_credential(challenge_b64: str, cred_id: bytes, cose_key: bytes) -> dict:
    rp_id_hash = hashlib.sha256(b"localhost").digest()
    flags = bytes([0x41])  # UP + AT
    sign_count = struct.pack(">I", 1)
    aaguid = b"\x00" * 16
    cred_len = struct.pack(">H", len(cred_id))
    auth_data = rp_id_hash + flags + sign_count + aaguid + cred_len + cred_id + cose_key

    attestation_obj = cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": auth_data})
    client_data = json.dumps(
        {
            "type": "webauthn.create",
            "challenge": challenge_b64,
            "origin": "http://localhost:5173",
        }
    ).encode("utf-8")

    cid_b64 = bytes_to_base64url(cred_id)
    return {
        "id": cid_b64,
        "rawId": cid_b64,
        "type": "public-key",
        "response": {
            "clientDataJSON": bytes_to_base64url(client_data),
            "attestationObject": bytes_to_base64url(attestation_obj),
            "transports": ["internal"],
        },
    }


def _make_assertion_credential(challenge_b64: str, cred_id: bytes, private_key, sign_count: int = 2) -> dict:
    rp_id_hash = hashlib.sha256(b"localhost").digest()
    flags = bytes([0x01])  # UP
    auth_data = rp_id_hash + flags + struct.pack(">I", sign_count)
    client_data = json.dumps(
        {
            "type": "webauthn.get",
            "challenge": challenge_b64,
            "origin": "http://localhost:5173",
        }
    ).encode("utf-8")
    client_hash = hashlib.sha256(client_data).digest()
    signature = private_key.sign(auth_data + client_hash, ec.ECDSA(hashes.SHA256()))

    cid_b64 = bytes_to_base64url(cred_id)
    return {
        "id": cid_b64,
        "rawId": cid_b64,
        "type": "public-key",
        "response": {
            "clientDataJSON": bytes_to_base64url(client_data),
            "authenticatorData": bytes_to_base64url(auth_data),
            "signature": bytes_to_base64url(signature),
        },
    }


@pytest.mark.asyncio
async def test_register_login_totp_passkey_and_csrf(client):
    # 1. Weak password rejected
    weak_res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "architect@asads.local",
            "username": "arch_lead",
            "password": "short",
            "full_name": "Lead Architect",
        },
    )
    assert weak_res.status_code == 422

    # 2. Strong password registration (first user becomes super_admin)
    reg_res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "architect@asads.local",
            "username": "arch_lead",
            "password": "Str0ng!ArchPass#2026",
            "full_name": "Lead Architect",
        },
    )
    assert reg_res.status_code == 201
    assert "super_admin" in reg_res.json()["roles"]

    # 3. Login with username
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "arch_lead", "password": "Str0ng!ArchPass#2026"},
    )
    assert login_res.status_code == 200
    csrf = login_res.json()["csrf_token"]

    # 4. CSRF protection blocks mutating request without X-CSRF-Token
    csrf_fail = await client.post("/api/v1/auth/totp/setup")
    assert csrf_fail.status_code == 403

    # 5. Setup & enable TOTP MFA
    totp_setup = await client.post("/api/v1/auth/totp/setup", headers={"X-CSRF-Token": csrf})
    assert totp_setup.status_code == 200
    secret = totp_setup.json()["secret"]
    code = pyotp.TOTP(secret).now()

    verify_totp = await client.post(
        "/api/v1/auth/totp/verify",
        json={"code": code},
        headers={"X-CSRF-Token": csrf},
    )
    assert verify_totp.status_code == 204

    # 6. Register a real cryptographic WebAuthn passkey
    pk_opts = await client.post(
        "/api/v1/auth/passkeys/register/options",
        json={"name": "YubiKey 5C"},
        headers={"X-CSRF-Token": csrf},
    )
    assert pk_opts.status_code == 200
    challenge_b64 = pk_opts.json()["challenge"]

    priv, cred_id, cose_key = _build_software_passkey_pair()
    cred_payload = _make_registration_credential(challenge_b64, cred_id, cose_key)
    pk_reg = await client.post(
        "/api/v1/auth/passkeys/register/verify",
        json={"name": "YubiKey 5C", "challenge": challenge_b64, "credential": cred_payload},
        headers={"X-CSRF-Token": csrf},
    )
    assert pk_reg.status_code == 201
    passkey_id = pk_reg.json()["id"]

    # 7. Logout, then authenticate passwordlessly using the registered Passkey
    logout_res = await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logout_res.status_code == 204

    auth_opts = await client.post("/api/v1/auth/passkeys/login/options", json={"identifier": "arch_lead"})
    assert auth_opts.status_code == 200
    login_challenge = auth_opts.json()["challenge"]
    assert len(auth_opts.json()["options"]["allowCredentials"]) == 1

    assertion = _make_assertion_credential(login_challenge, cred_id, priv, sign_count=2)
    pk_login = await client.post(
        "/api/v1/auth/passkeys/login/verify",
        json={"challenge": login_challenge, "credential": assertion},
    )
    assert pk_login.status_code == 200
    new_csrf = pk_login.json()["csrf_token"]

    # 8. List & rename passkey
    listed = await client.get("/api/v1/auth/passkeys")
    assert listed.status_code == 200
    assert any(p["id"] == passkey_id for p in listed.json())

    # 9. Verify session & login history recorded
    hist = await client.get("/api/v1/auth/login-history")
    assert hist.status_code == 200
    assert any(h["auth_method"] == "passkey" and h["success"] for h in hist.json())

    # Disable TOTP so subsequent tests stay clean
    disable_res = await client.post(
        "/api/v1/auth/totp/disable",
        json={"code": pyotp.TOTP(secret).now()},
        headers={"X-CSRF-Token": new_csrf},
    )
    assert disable_res.status_code == 204
