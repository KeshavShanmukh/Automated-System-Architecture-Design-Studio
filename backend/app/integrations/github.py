"""Minimal, SSRF-safe GitHub client used to import public repositories as ZIP archives."""

from __future__ import annotations

import re
from dataclasses import dataclass

import httpx

from app.core.exceptions import NotFoundError, ValidationDomainError

API_HOST = "api.github.com"
ALLOWED_DOWNLOAD_HOSTS = {"api.github.com", "codeload.github.com"}
_OWNER_RE = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})"
_REPO_RE = r"[A-Za-z0-9._-]{1,100}"
_REF_RE = re.compile(r"^[A-Za-z0-9._/-]{1,200}$")
_URL_RE = re.compile(
    rf"^(?:https?://)?(?:www\.)?github\.com/(?P<owner>{_OWNER_RE})/(?P<repo>{_REPO_RE}?)(?:\.git)?/?$"
)
_SHORT_RE = re.compile(rf"^(?P<owner>{_OWNER_RE})/(?P<repo>{_REPO_RE})$")


@dataclass(frozen=True)
class RepoRef:
    owner: str
    repo: str
    ref: str | None = None

    @property
    def label(self) -> str:
        return f"github:{self.owner}/{self.repo}" + (f"@{self.ref}" if self.ref else "")

    @property
    def zip_name(self) -> str:
        return f"{self.owner}-{self.repo}.zip"


def parse_repo_ref(value: str, ref: str | None = None) -> RepoRef:
    """Accept 'owner/repo' or a github.com URL. Anything else is rejected."""
    text = (value or "").strip()
    match = _URL_RE.match(text) or _SHORT_RE.match(text)
    if not match:
        raise ValidationDomainError("Provide a GitHub repository as 'owner/repo' or a github.com URL.", code="INVALID_REPO")
    repo = match.group("repo")
    if repo.endswith(".git"):
        repo = repo[:-4]
    if repo in {".", ".."} or not repo:
        raise ValidationDomainError("Invalid repository name.", code="INVALID_REPO")
    clean_ref = (ref or "").strip() or None
    if clean_ref and (not _REF_RE.match(clean_ref) or ".." in clean_ref):
        raise ValidationDomainError("Invalid branch, tag or commit reference.", code="INVALID_REF")
    return RepoRef(match.group("owner"), repo, clean_ref)


async def download_repo_zip(
    target: RepoRef,
    max_bytes: int,
    transport: httpx.AsyncBaseTransport | None = None,
    token: str | None = None,
) -> bytes:
    """Download the repository ZIP, enforcing a host allow-list and a hard size cap."""
    path = f"/repos/{target.owner}/{target.repo}/zipball" + (f"/{target.ref}" if target.ref else "")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "asads-github-import"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    async with httpx.AsyncClient(
        base_url=f"https://{API_HOST}", headers=headers, follow_redirects=True, timeout=60, transport=transport
    ) as client:
        async with client.stream("GET", path) as resp:
            if resp.url.host not in ALLOWED_DOWNLOAD_HOSTS:
                raise ValidationDomainError("Download redirected to a disallowed host.", code="BAD_REDIRECT")
            if resp.status_code == 404:
                raise NotFoundError("GitHub repository (or it is private)")
            if resp.status_code in (403, 429):
                raise ValidationDomainError("GitHub rate limit reached; try again later.", code="GITHUB_RATE_LIMIT")
            if resp.status_code != 200:
                raise ValidationDomainError(f"GitHub returned HTTP {resp.status_code}.", code="GITHUB_ERROR")
            declared = int(resp.headers.get("content-length", "0") or 0)
            if declared > max_bytes:
                raise ValidationDomainError("Repository archive exceeds the size limit.", code="ZIP_TOO_LARGE")
            chunks: list[bytes] = []
            total = 0
            async for chunk in resp.aiter_bytes():
                total += len(chunk)
                if total > max_bytes:
                    raise ValidationDomainError("Repository archive exceeds the size limit.", code="ZIP_TOO_LARGE")
                chunks.append(chunk)
    return b"".join(chunks)
