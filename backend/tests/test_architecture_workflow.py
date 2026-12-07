"""Tests for projects, studio diagrams, analysis engine, dependency explorer, recommendations, codebase analyzer, docs & versions."""

from __future__ import annotations

import io
import zipfile

import pytest


async def _login_as_developer(client):
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "developer@asads.local",
            "username": "dev_user",
            "password": "K9!SecureArch#2026",
            "full_name": "Senior Developer",
        },
    )
    assert reg.status_code == 201
    res = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "dev_user", "password": "K9!SecureArch#2026"},
    )
    assert res.status_code == 200
    return res.json()["csrf_token"]


@pytest.mark.asyncio
async def test_full_architecture_workflow(client):
    csrf = await _login_as_developer(client)
    headers = {"X-CSRF-Token": csrf}

    # 1. Create Project
    proj_res = await client.post(
        "/api/v1/projects",
        json={
            "name": "Core Banking Modernization",
            "description": "Event-driven banking architecture",
            "architecture_pattern": "Modular Monolith",
        },
        headers=headers,
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["id"]

    # 2. Instantiate anti-pattern template & run rule-based analysis
    diag_res = await client.post(
        f"/api/v1/projects/{project_id}/diagrams/from-template",
        json={"template_id": "anti-pattern-demo", "name": "Legacy Baseline"},
        headers=headers,
    )
    assert diag_res.status_code == 201
    diagram_id = diag_res.json()["id"]

    analysis_before = await client.post(f"/api/v1/diagrams/{diagram_id}/analyze", headers=headers)
    assert analysis_before.status_code == 201
    before_data = analysis_before.json()
    rule_codes = {i["rule_code"] for i in before_data["issues"]}
    assert "ARCH-DEP-001" in rule_codes  # Circular dependency detected
    assert "ARCH-SOC-001" in rule_codes  # Frontend directly hitting DB
    assert before_data["health_score"] < 70

    # 3. Dependency explorer check
    dep_res = await client.get(f"/api/v1/diagrams/{diagram_id}/dependencies")
    assert dep_res.status_code == 200
    assert len(dep_res.json()["cycles"]) >= 1

    # 4. Instantiate clean template & compare before vs after
    clean_diag = await client.post(
        f"/api/v1/projects/{project_id}/diagrams/from-template",
        json={"template_id": "scalable-microservices", "name": "Target Architecture"},
        headers=headers,
    )
    assert clean_diag.status_code == 201
    clean_id = clean_diag.json()["id"]

    analysis_after = await client.post(f"/api/v1/diagrams/{clean_id}/analyze", headers=headers)
    assert analysis_after.status_code == 201
    after_data = analysis_after.json()
    assert after_data["health_score"] > before_data["health_score"]

    cmp_res = await client.get(
        f"/api/v1/analyses/compare?before_id={before_data['id']}&after_id={after_data['id']}"
    )
    assert cmp_res.status_code == 200
    assert cmp_res.json()["health_score_delta"] > 0

    # 5. Pattern Recommendation Engine (14 patterns)
    rec_res = await client.post(
        "/api/v1/recommendations/evaluate",
        json={
            "project_id": project_id,
            "team_size": 10,
            "expected_rps": 1500,
            "domain_complexity": "high",
            "consistency_requirement": "strong",
        },
        headers=headers,
    )
    assert rec_res.status_code == 200
    assert len(rec_res.json()) == 14

    # 6. Auto-generate diagram & run auto-layout
    gen_res = await client.post(
        f"/api/v1/projects/{project_id}/diagrams/generate",
        json={
            "diagram_type": "deployment",
            "name": "Production Topology",
            "system_name": "BankingCore",
            "services": ["LedgerService", "PaymentService"],
            "datastores": ["LedgerPostgres"],
        },
        headers=headers,
    )
    assert gen_res.status_code == 201

    # 7. Safe Codebase ZIP upload + static analysis (no code executed)
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("app/ui/page.py", "import app.db.repo\ndef render(): return 1\n")
        zf.writestr("app/db/repo.py", "def query():\n    if True:\n        return []\n")
        zf.writestr("src/index.ts", "import { service } from './service';\nexport class App {}\n")
    zip_buf.seek(0)

    scan_res = await client.post(
        f"/api/v1/projects/{project_id}/codebase/upload-zip",
        files={"file": ("sample_repo.zip", zip_buf.getvalue(), "application/zip")},
        headers=headers,
    )
    assert scan_res.status_code == 201
    scan_data = scan_res.json()
    assert scan_data["total_files"] == 3
    assert "Python" in scan_data["languages"]
    assert "TypeScript" in scan_data["languages"]

    # Reject malicious zip-slip traversal
    bad_zip = io.BytesIO()
    with zipfile.ZipFile(bad_zip, "w") as zf:
        zf.writestr("../../evil.py", "print('pwn')")
    bad_zip.seek(0)
    bad_res = await client.post(
        f"/api/v1/projects/{project_id}/codebase/upload-zip",
        files={"file": ("evil.zip", bad_zip.getvalue(), "application/zip")},
        headers=headers,
    )
    assert bad_res.status_code == 422

    # 8. Documentation Generation (Markdown & PDF)
    doc_md = await client.post(
        f"/api/v1/projects/{project_id}/docs/generate",
        json={"doc_type": "sdd", "format": "markdown"},
        headers=headers,
    )
    assert doc_md.status_code == 201
    assert "Core Banking Modernization" in doc_md.json()["content_text"]

    doc_pdf = await client.post(
        f"/api/v1/projects/{project_id}/docs/generate",
        json={"doc_type": "hld", "format": "pdf"},
        headers=headers,
    )
    assert doc_pdf.status_code == 201
    export_pdf = await client.get(f"/api/v1/docs/{doc_pdf.json()['id']}/export")
    assert export_pdf.status_code == 200
    assert export_pdf.headers["content-type"] == "application/pdf"

    # 9. Version Snapshot & Dashboard
    v_res = await client.post(
        f"/api/v1/projects/{project_id}/versions",
        json={"tag": "v1.0", "change_summary": "Initial baseline & target diagrams"},
        headers=headers,
    )
    assert v_res.status_code == 201

    dash_res = await client.get("/api/v1/dashboard/summary")
    assert dash_res.status_code == 200
    assert dash_res.json()["total_projects"] >= 1
    assert dash_res.json()["total_diagrams"] >= 3
