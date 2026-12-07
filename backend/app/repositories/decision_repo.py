"""Persistence for Architecture Decision Records."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.decisions import ArchitectureDecision
from app.repositories.base import BaseRepository


class DecisionRepository(BaseRepository[ArchitectureDecision]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, ArchitectureDecision)

    async def next_number(self, project_id: str) -> int:
        stmt = select(func.coalesce(func.max(ArchitectureDecision.number), 0)).where(
            ArchitectureDecision.project_id == project_id
        )
        return int((await self.session.execute(stmt)).scalar_one()) + 1

    async def get_for_project(self, project_id: str, decision_id: str) -> ArchitectureDecision | None:
        stmt = select(ArchitectureDecision).where(
            ArchitectureDecision.project_id == project_id, ArchitectureDecision.id == decision_id
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_for_project(
        self, project_id: str, status: str | None = None, search: str | None = None
    ) -> Sequence[ArchitectureDecision]:
        stmt = select(ArchitectureDecision).where(ArchitectureDecision.project_id == project_id)
        if status:
            stmt = stmt.where(ArchitectureDecision.status == status)
        if search:
            like = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    ArchitectureDecision.title.ilike(like),
                    ArchitectureDecision.context.ilike(like),
                    ArchitectureDecision.decision.ilike(like),
                )
            )
        stmt = stmt.order_by(ArchitectureDecision.number)
        return (await self.session.execute(stmt)).scalars().all()
