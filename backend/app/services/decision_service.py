"""Business rules for Architecture Decision Records: numbering, lifecycle, supersession, export."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models.decisions import ArchitectureDecision
from app.repositories.decision_repo import DecisionRepository

# Allowed lifecycle transitions. Terminal states have no outgoing edges.
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "proposed": {"accepted", "rejected"},
    "accepted": {"deprecated", "superseded"},
    "rejected": set(),
    "deprecated": set(),
    "superseded": set(),
}


def can_transition(current: str, target: str) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, set())


def render_markdown(adr: ArchitectureDecision) -> str:
    """Render one ADR in the classic Nygard-style Markdown layout."""
    lines = [
        f"# ADR-{adr.number:04d}: {adr.title}",
        "",
        f"- **Status:** {adr.status}",
    ]
    if adr.tags_json:
        lines.append(f"- **Tags:** {', '.join(adr.tags_json)}")
    if adr.supersedes_id:
        lines.append(f"- **Supersedes:** {adr.supersedes_id}")
    for heading, body in (
        ("Context", adr.context),
        ("Decision", adr.decision),
        ("Consequences", adr.consequences),
    ):
        lines += ["", f"## {heading}", "", body.strip() or "_Not provided._"]
    return "\n".join(lines) + "\n"


def render_log(decisions: Sequence[ArchitectureDecision]) -> str:
    if not decisions:
        return "# Architecture Decision Log\n\n_No decisions recorded._\n"
    index = ["# Architecture Decision Log", "", "| # | Title | Status |", "|---|-------|--------|"]
    index += [f"| {d.number:04d} | {d.title} | {d.status} |" for d in decisions]
    return "\n".join(index) + "\n\n---\n\n" + "\n---\n\n".join(render_markdown(d) for d in decisions)


class DecisionService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = DecisionRepository(session)

    async def _require(self, project_id: str, decision_id: str) -> ArchitectureDecision:
        adr = await self.repo.get_for_project(project_id, decision_id)
        if not adr:
            raise NotFoundError("Architecture decision")
        return adr

    async def create(self, project_id: str, user_id: str, data: dict) -> ArchitectureDecision:
        superseded: ArchitectureDecision | None = None
        supersedes_id = data.get("supersedes_id")
        if supersedes_id:
            superseded = await self._require(project_id, supersedes_id)
            if superseded.status != "accepted":
                raise ValidationDomainError("Only an accepted decision can be superseded.")
        adr = ArchitectureDecision(
            project_id=project_id,
            number=await self.repo.next_number(project_id),
            title=data["title"],
            context=data.get("context", ""),
            decision=data.get("decision", ""),
            consequences=data.get("consequences", ""),
            tags_json=data.get("tags", []),
            supersedes_id=supersedes_id,
            created_by=user_id,
        )
        await self.repo.add(adr)
        if superseded:
            superseded.status = "superseded"
            await self.session.flush()
        await self.session.commit()
        return adr

    async def get(self, project_id: str, decision_id: str) -> ArchitectureDecision:
        return await self._require(project_id, decision_id)

    async def list(
        self, project_id: str, status: str | None = None, tag: str | None = None, search: str | None = None
    ) -> list[ArchitectureDecision]:
        items = list(await self.repo.list_for_project(project_id, status, search))
        if tag:
            wanted = tag.strip().lower()
            items = [d for d in items if wanted in (d.tags_json or [])]
        return items

    async def update(self, project_id: str, decision_id: str, updates: dict) -> ArchitectureDecision:
        adr = await self._require(project_id, decision_id)
        if adr.status not in {"proposed", "accepted"}:
            raise ConflictError(f"A {adr.status} decision is immutable.")
        if adr.status == "accepted" and {"context", "decision"} & {k for k, v in updates.items() if v is not None}:
            raise ConflictError("Accepted decisions cannot change context or decision; supersede them instead.")
        for key, value in updates.items():
            if value is None:
                continue
            setattr(adr, "tags_json" if key == "tags" else key, value)
        await self.session.commit()
        return adr

    async def change_status(self, project_id: str, decision_id: str, target: str) -> ArchitectureDecision:
        adr = await self._require(project_id, decision_id)
        if target == "superseded":
            raise ValidationDomainError("Create a new decision that supersedes this one instead.")
        if not can_transition(adr.status, target):
            raise ConflictError(f"Cannot move a decision from '{adr.status}' to '{target}'.")
        adr.status = target
        await self.session.commit()
        return adr

    async def delete(self, project_id: str, decision_id: str) -> None:
        adr = await self._require(project_id, decision_id)
        if adr.status != "proposed":
            raise ConflictError("Only proposed decisions can be deleted; deprecate accepted ones.")
        await self.repo.delete(adr)
        await self.session.commit()

    async def stats(self, project_id: str) -> dict:
        items = await self.repo.list_for_project(project_id)
        by_tag = Counter(t for d in items for t in (d.tags_json or []))
        return {
            "total": len(items),
            "by_status": dict(Counter(d.status for d in items)),
            "by_tag": dict(by_tag.most_common()),
        }
