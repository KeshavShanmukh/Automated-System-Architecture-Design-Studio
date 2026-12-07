"""Tests for the GitHub repository import feature (no real network access)."""

from __future__ import annotations

import io
import zipfile

import httpx
import pytest

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.integrations.github import RepoRef, download_repo_zip, parse_repo_ref

# ---------- parsing & validation ----------


@pytest.mark.parametrize(
    ("value", "owner", "repo"),
    [
        ("octocat/Hello-World", "octocat", "Hello-World"),
        ("https://github.com/octocat/Hello-World", "octocat", "Hello-World"),
        ("https://github.com/octocat/Hello-World.git", "octocat", "Hello-World"),
        ("github.com/octocat/Hello-World/", "octocat", "Hello-World"),
        ("  http://www.github.com/a/b.c  ", "a", "b.c"),
    ],
)
def test_parse_valid_references(value, owner, repo):
    ref = parse_repo_ref(value)
    assert (ref.owner, ref.repo) == (owner, repo)


@pytest.mark.parametrize(
    "value",
    [
        "",
        "justaname",
        "https://evil.com/octocat/Hello-World",
        "https://github.com.evil.com/octocat/Hello-World",
        "https://github.com/octocat",
        "http://169.254.169.254/latest/meta-data",
        "octocat/../etc",
        "a/b/c",
        "-bad/repo",
    ],
)
def test_parse_rejects_unsafe_or_invalid(value):
    with pytest.raises(ValidationDomainError):
        parse_repo_ref(value)


@pytest.mark.parametrize("ref", ["../secret", "a b", "x;rm", "a" * 201])
def test_parse_rejects_bad_refs(ref):
    with pytest.raises(ValidationDomainError):
        parse_repo_ref("octocat/Hello-World", ref)


def test_labels_and_zip_name():
    r = parse_repo_ref("octocat/Hello-World", "v1.2")
    assert r.label == "github:octocat/Hello-World@v1.2"
    assert r.zip_name == "octocat-Hello-World.zip"
    assert RepoRef("a", "b").label == "github:a/b"


# ---------- download logic via mocked transport ----------


def _zip_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("repo-abc/app.py", "import os\n\n\ndef run():\n    return 1\n")
        zf.writestr("repo-abc/web/index.js", "export const x = 1;\n")
    return buf.getvalue()


def _transport(handler):
    return httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_download_success_and_url_building():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        return httpx.Response(200, content=_zip_bytes())

    data = await download_repo_zip(RepoRef("octocat", "Hello", "main"), 10_000_000, _transport(handler))
    assert seen["path"] == "/repos/octocat/Hello/zipball/main"
    assert zipfile.ZipFile(io.BytesIO(data)).namelist()


@pytest.mark.asyncio
async def test_download_sends_token_when_given():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, content=b"PK")

    await download_repo_zip(RepoRef("a", "b"), 100, _transport(handler), token="tok")
    assert seen["auth"] == "Bearer tok"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "exc", "code"),
    [(404, NotFoundError, None), (403, ValidationDomainError, "GITHUB_RATE_LIMIT"), (500, ValidationDomainError, "GITHUB_ERROR")],
)
async def test_download_error_statuses(status, exc, code):
    def handler(request):
        return httpx.Response(status)

    with pytest.raises(exc) as info:
        await download_repo_zip(RepoRef("a", "b"), 100, _transport(handler))
    if code:
        assert info.value.code == code


@pytest.mark.asyncio
async def test_download_enforces_size_cap():
    def handler(request):
        return httpx.Response(200, content=b"x" * 5000)

    with pytest.raises(ValidationDomainError) as info:
        await download_repo_zip(RepoRef("a", "b"), 1000, _transport(handler))
    assert info.value.code == "ZIP_TOO_LARGE"


@pytest.mark.asyncio
async def test_download_rejects_redirect_to_foreign_host():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.github.com":
            return httpx.Response(302, headers={"location": "https://evil.example.com/x.zip"})
        return httpx.Response(200, content=b"PK")

    with pytest.raises(ValidationDomainError) as info:
        await download_repo_zip(RepoRef("a", "b"), 1000, _transport(handler))
    assert info.value.code == "BAD_REDIRECT"


@pytest.mark.asyncio
async def test_download_follows_redirect_to_codeload():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.github.com":
            return httpx.Response(302, headers={"location": "https://codeload.github.com/a/b/legacy.zip/main"})
        return httpx.Response(200, content=_zip_bytes())

    assert await download_repo_zip(RepoRef("a", "b"), 10_000_000, _transport(handler))


# ---------- API integration ----------


async def _setup(client):
    await client.post(
        "/api/v1/auth/register",
        json={"email": "gh@asads.local", "username": "gh_user", "password": "K9!SecureArch#2026", "full_name": "GH User"},
    )
    res = await client.post("/api/v1/auth/login", json={"identifier": "gh_user", "password": "K9!SecureArch#2026"})
    headers = {"X-CSRF-Token": res.json()["csrf_token"]}
    proj = await client.post("/api/v1/projects", json={"name": "GH Project"}, headers=headers)
    return proj.json()["id"], headers


@pytest.mark.asyncio
async def test_scan_github_endpoint(client, monkeypatch):
    async def fake_download(target, max_bytes, **_):
        assert (target.owner, target.repo, target.ref) == ("octocat", "Hello-World", "main")
        return _zip_bytes()

    monkeypatch.setattr("app.services.analysis_service.download_repo_zip", fake_download)
    pid, h = await _setup(client)
    res = await client.post(
        f"/api/v1/projects/{pid}/codebase/scan-github",
        json={"repo": "https://github.com/octocat/Hello-World", "ref": "main"},
        headers=h,
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["scan_mode"] == "github"
    assert body["source_label"] == "github:octocat/Hello-World@main"
    assert body["total_files"] >= 2


@pytest.mark.asyncio
async def test_scan_github_endpoint_validation_and_auth(client):
    res = await client.post("/api/v1/projects/x/codebase/scan-github", json={"repo": "a/b"})
    assert res.status_code == 401
    pid, h = await _setup(client)
    bad = await client.post(
        f"/api/v1/projects/{pid}/codebase/scan-github", json={"repo": "https://evil.com/a/b"}, headers=h
    )
    assert bad.status_code == 422
