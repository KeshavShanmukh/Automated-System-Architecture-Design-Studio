"""Additional tests for account lockout, admin recovery approval, RBAC, 10-language parsers, and LOC auditor."""

from __future__ import annotations

import io
import zipfile

import pytest


@pytest.mark.asyncio
async def test_lockout_admin_recovery_and_rbac(client):
    # First user = super_admin
    r1 = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "boss@asads.local",
            "username": "boss_admin",
            "password": "X9!AdminSec#2026",
            "full_name": "Super Admin",
        },
    )
    assert r1.status_code == 201

    # Second user = software_architect
    r2 = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "user2@asads.local",
            "username": "alice_dev",
            "password": "K8!DevMember#2026",
            "full_name": "Alice Developer",
        },
    )
    assert r2.status_code == 201
    alice_id = r2.json()["id"]

    # Trigger lockout on alice_dev with 5 wrong password attempts
    for _ in range(5):
        fail = await client.post(
            "/api/v1/auth/login",
            json={"identifier": "alice_dev", "password": "WrongPassword!999"},
        )
        assert fail.status_code == 401

    locked = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "alice_dev", "password": "K8!DevMember#2026"},
    )
    assert locked.status_code == 401
    assert locked.json()["error"]["code"] == "ACCOUNT_LOCKED"

    # Login as super_admin, assign viewer role to test RBAC, and approve password recovery
    boss_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "boss_admin", "password": "X9!AdminSec#2026"},
    )
    assert boss_login.status_code == 200
    csrf = boss_login.json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}

    # Admin unlock + password reset request/approve/confirm
    unlock = await client.post(f"/api/v1/admin/users/{alice_id}/unlock", headers=headers)
    assert unlock.status_code == 200

    req_reset = await client.post("/api/v1/auth/password/reset-request", json={"identifier": "alice_dev"})
    assert req_reset.status_code == 200
    req_id = req_reset.json()["request_id"]

    approve = await client.post(f"/api/v1/admin/recovery-requests/{req_id}/approve", headers=headers)
    assert approve.status_code == 200
    reset_token = approve.json()["reset_token"]

    confirm = await client.post(
        "/api/v1/auth/password/reset-confirm",
        json={"token": reset_token, "new_password": "M7!NewStrong#2026"},
    )
    assert confirm.status_code == 204

    # Downgrade alice to viewer & verify RBAC blocks admin endpoints
    await client.post(
        f"/api/v1/admin/users/{alice_id}/roles",
        json={"role_name": "viewer"},
        headers=headers,
    )
    await client.post("/api/v1/auth/logout", headers=headers)

    alice_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "alice_dev", "password": "M7!NewStrong#2026"},
    )
    assert alice_login.status_code == 200

    forbidden = await client.get("/api/v1/admin/users")
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_multi_language_parsers_and_loc_report(client):
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "polyglot@asads.local",
            "username": "poly_user",
            "password": "Z5!MultiLang#2026",
            "full_name": "Polyglot Architect",
        },
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "poly_user", "password": "Z5!MultiLang#2026"},
    )
    headers = {"X-CSRF-Token": login.json()["csrf_token"]}

    proj = await client.post("/api/v1/projects", json={"name": "Polyglot System"}, headers=headers)
    pid = proj.json()["id"]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("App.java", "import java.util.List;\npublic class App { public void run() {} }\n")
        zf.writestr("main.go", 'package main\nimport "fmt"\ntype Svc struct{}\nfunc Run() { fmt.Println("hi") }\n')
        zf.writestr("core.cpp", "#include <vector>\nclass Engine {};\nint calc(int x) { if (x>0) return 1; return 0; }\n")
        zf.writestr("Service.cs", "using System;\npublic class OrderSvc { public void Handle() {} }\n")
        zf.writestr("ctrl.php", "<?php\nuse App\\Repo;\nclass Ctrl { function index() {} }\n")
        zf.writestr("worker.rb", "require 'json'\nclass Worker\n  def perform\n  end\nend\n")
        zf.writestr("util.c", "#include <stdio.h>\nint add(int a, int b) { return a + b; }\n")
        zf.writestr("web.js", "import api from './api';\nfunction boot() { return api; }\n")
    buf.seek(0)

    scan = await client.post(
        f"/api/v1/projects/{pid}/codebase/upload-zip",
        files={"file": ("poly.zip", buf.getvalue(), "application/zip")},
        headers=headers,
    )
    assert scan.status_code == 201
    langs = scan.json()["languages"]
    for expected in ("Java", "Go", "C++", "C#", "PHP", "Ruby", "C", "JavaScript"):
        assert expected in langs

    loc_res = await client.get("/api/v1/admin/loc-report")
    assert loc_res.status_code == 200
    assert loc_res.json()["production_executable_loc"] > 0
    assert loc_res.json()["test_executable_loc"] > 0
