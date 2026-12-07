"""Tests for the Architecture Decision Record module (unit + API)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.schemas.decisions import DecisionCreate
from app.services.decision_service import ALLOWED_TRANSITIONS, can_transition, render_log, render_markdown

# ---------- pure unit tests ----------


@pytest.mark.parametrize(
    ("current", "target", "ok"),
    [
        ("proposed", "accepted", True),
        ("proposed", "rejected", True),
        ("proposed", "deprecated", False),
        ("accepted", "deprecated", True),
        ("accepted", "superseded", True),
        ("accepted", "proposed", False),
        ("rejected", "accepted", False),
        ("deprecated", "accepted", False),
        ("unknown", "accepted", False),
    ],
)
def test_transition_rules(current, target, ok):
    assert can_transition(current, target) is ok


def test_terminal_states_have_no_exits():
    for state in ("rejected", "deprecated", "superseded"):
        assert ALLOWED_TRANSITIONS[state] == set()


def test_tags_are_normalized_and_deduplicated():
    payload = DecisionCreate(title="Use PostgreSQL", tags=[" DB ", "db", "Storage", ""])
    assert payload.tags == ["db", "storage"]


def _adr(**kw):
    base = dict(
        number=7,
        title="Adopt CQRS",
        status="accepted",
        tags_json=["patterns"],
        supersedes_id=None,
        context="Reads dominate.",
        decision="Split read/write models.",
        consequences="",
    )
    base.update(kw)
    return SimpleNamespace(**base)


def test_markdown_rendering():
    md = render_markdown(_adr())
    assert md.startswith("# ADR-0007: Adopt CQRS")
    assert "- **Status:** accepted" in md
    assert "- **Tags:** patterns" in md
    assert "## Consequences\n\n_Not provided._" in md


def test_log_rendering_has_index_table():
    assert "_No decisions recorded._" in render_log([])
    log = render_log([_adr(number=1, title="A"), _adr(number=2, title="B", status="proposed")])
    assert "| 0001 | A | accepted |" in log
    assert "| 0002 | B | proposed |" in log


# ---------- API tests ----------


async def _setup(client):
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "adr@asads.local",
            "username": "adr_user",
            "password": "K9!SecureArch#2026",
            "full_name": "ADR Author",
        },
    )
    res = await client.post(
        "/api/v1/auth/login", json={"identifier": "adr_user", "password": "K9!SecureArch#2026"}
    )
    headers = {"X-CSRF-Token": res.json()["csrf_token"]}
    proj = await client.post("/api/v1/projects", json={"name": "ADR Project"}, headers=headers)
    return proj.json()["id"], headers


async def _create(client, pid, headers, **body):
    body.setdefault("title", "Use event sourcing")
    res = await client.post(f"/api/v1/projects/{pid}/decisions", json=body, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


@pytest.mark.asyncio
async def test_create_numbers_sequentially_and_lists(client):
    pid, h = await _setup(client)
    a = await _create(client, pid, h, title="First decision", tags=["Data"])
    b = await _create(client, pid, h, title="Second decision", tags=["api", "data"])
    assert (a["number"], b["number"]) == (1, 2)
    assert a["status"] == "proposed"
    assert b["tags"] == ["api", "data"]

    listing = (await client.get(f"/api/v1/projects/{pid}/decisions")).json()
    assert [d["number"] for d in listing] == [1, 2]

    by_tag = (await client.get(f"/api/v1/projects/{pid}/decisions", params={"tag": "api"})).json()
    assert [d["title"] for d in by_tag] == ["Second decision"]

    found = (await client.get(f"/api/v1/projects/{pid}/decisions", params={"search": "first"})).json()
    assert [d["number"] for d in found] == [1]


@pytest.mark.asyncio
async def test_status_lifecycle_and_immutability(client):
    pid, h = await _setup(client)
    adr = await _create(client, pid, h, context="Because.", decision="Do X.")
    base = f"/api/v1/projects/{pid}/decisions/{adr['id']}"

    bad = await client.post(f"{base}/status", json={"status": "deprecated"}, headers=h)
    assert bad.status_code == 409

    ok = await client.post(f"{base}/status", json={"status": "accepted"}, headers=h)
    assert ok.status_code == 200 and ok.json()["status"] == "accepted"

    frozen = await client.patch(base, json={"decision": "Do Y."}, headers=h)
    assert frozen.status_code == 409
    tags = await client.patch(base, json={"tags": ["x"]}, headers=h)
    assert tags.status_code == 200 and tags.json()["tags"] == ["x"]

    cannot_delete = await client.delete(base, headers=h)
    assert cannot_delete.status_code == 409


@pytest.mark.asyncio
async def test_supersession_flow(client):
    pid, h = await _setup(client)
    old = await _create(client, pid, h, title="Use MySQL")
    base_old = f"/api/v1/projects/{pid}/decisions/{old['id']}"

    premature = await client.post(
        f"/api/v1/projects/{pid}/decisions",
        json={"title": "Use PostgreSQL", "supersedes_id": old["id"]},
        headers=h,
    )
    assert premature.status_code in (400, 422)

    await client.post(f"{base_old}/status", json={"status": "accepted"}, headers=h)
    new = await _create(client, pid, h, title="Use PostgreSQL", supersedes_id=old["id"])
    assert new["supersedes_id"] == old["id"]
    assert (await client.get(base_old)).json()["status"] == "superseded"

    direct = await client.post(f"{base_old}/status", json={"status": "superseded"}, headers=h)
    assert direct.status_code in (400, 409, 422)


@pytest.mark.asyncio
async def test_delete_stats_and_export(client):
    pid, h = await _setup(client)
    a = await _create(client, pid, h, title="Keep me", tags=["core"], context="ctx", decision="dec")
    b = await _create(client, pid, h, title="Remove me")

    assert (await client.delete(f"/api/v1/projects/{pid}/decisions/{b['id']}", headers=h)).status_code == 204
    assert (await client.get(f"/api/v1/projects/{pid}/decisions/{b['id']}")).status_code == 404

    stats = (await client.get(f"/api/v1/projects/{pid}/decisions/stats")).json()
    assert stats == {"total": 1, "by_status": {"proposed": 1}, "by_tag": {"core": 1}}

    one = await client.get(f"/api/v1/projects/{pid}/decisions/{a['id']}/export")
    assert one.headers["content-type"].startswith("text/markdown")
    assert "# ADR-0001: Keep me" in one.text

    log = await client.get(f"/api/v1/projects/{pid}/decisions/export")
    assert "# Architecture Decision Log" in log.text


@pytest.mark.asyncio
async def test_requires_authentication_and_project_scope(client):
    res = await client.get("/api/v1/projects/nope/decisions")
    assert res.status_code == 401
    pid, h = await _setup(client)
    missing = await client.get(f"/api/v1/projects/{pid}/decisions/does-not-exist")
    assert missing.status_code == 404
    bad_title = await client.post(f"/api/v1/projects/{pid}/decisions", json={"title": "x"}, headers=h)
    assert bad_title.status_code == 422
