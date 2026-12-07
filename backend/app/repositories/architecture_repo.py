"""Architecture diagrams, components, connections, and version snapshots repository."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.architecture import (
    ArchitectureComponent,
    ArchitectureConnection,
    ArchitectureDiagram,
    ArchitectureVersion,
)


class ArchitectureRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_diagrams(self, project_id: str) -> Sequence[ArchitectureDiagram]:
        stmt = (
            select(ArchitectureDiagram)
            .where(ArchitectureDiagram.project_id == project_id)
            .order_by(ArchitectureDiagram.updated_at.desc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def get_diagram_full(self, diagram_id: str) -> ArchitectureDiagram | None:
        stmt = (
            select(ArchitectureDiagram)
            .where(ArchitectureDiagram.id == diagram_id)
            .options(
                selectinload(ArchitectureDiagram.components),
                selectinload(ArchitectureDiagram.connections),
            )
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def replace_diagram_elements(
        self,
        diagram_id: str,
        components: list[ArchitectureComponent],
        connections: list[ArchitectureConnection],
    ) -> None:
        await self.session.execute(
            delete(ArchitectureConnection).where(ArchitectureConnection.diagram_id == diagram_id)
        )
        await self.session.execute(
            delete(ArchitectureComponent).where(ArchitectureComponent.diagram_id == diagram_id)
        )
        await self.session.flush()
        for comp in components:
            self.session.add(comp)
        await self.session.flush()
        for conn in connections:
            self.session.add(conn)
        await self.session.flush()

    async def list_versions(self, project_id: str) -> Sequence[ArchitectureVersion]:
        stmt = (
            select(ArchitectureVersion)
            .where(ArchitectureVersion.project_id == project_id)
            .order_by(ArchitectureVersion.version_number.desc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def get_version(self, version_id: str) -> ArchitectureVersion | None:
        return await self.session.get(ArchitectureVersion, version_id)

    async def next_version_number(self, project_id: str) -> int:
        stmt = select(func.coalesce(func.max(ArchitectureVersion.version_number), 0)).where(
            ArchitectureVersion.project_id == project_id
        )
        current = int((await self.session.execute(stmt)).scalar_one())
        return current + 1

    async def count_diagrams(self) -> int:
        res = await self.session.execute(select(func.count(ArchitectureDiagram.id)))
        return int(res.scalar_one())
