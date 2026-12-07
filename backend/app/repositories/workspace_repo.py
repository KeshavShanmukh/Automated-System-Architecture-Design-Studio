"""Workspace, organization, and project collaboration repository."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.workspace import Organization, OrganizationMember, Project, ProjectMember


class WorkspaceRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_organizations_for_user(self, user_id: str, is_admin: bool = False) -> Sequence[Organization]:
        if is_admin:
            stmt = select(Organization).order_by(Organization.name)
        else:
            stmt = (
                select(Organization)
                .outerjoin(OrganizationMember, OrganizationMember.organization_id == Organization.id)
                .where(or_(Organization.created_by == user_id, OrganizationMember.user_id == user_id))
                .distinct()
                .order_by(Organization.name)
            )
        return (await self.session.execute(stmt)).scalars().all()

    async def get_organization(self, org_id: str) -> Organization | None:
        stmt = (
            select(Organization)
            .where(Organization.id == org_id)
            .options(selectinload(Organization.members))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_organization_by_slug(self, slug: str) -> Organization | None:
        return (await self.session.execute(select(Organization).where(Organization.slug == slug))).scalar_one_or_none()

    async def list_projects_for_user(
        self,
        user_id: str,
        is_admin: bool = False,
        status_filter: str | None = None,
        search: str | None = None,
    ) -> Sequence[Project]:
        stmt = select(Project).options(selectinload(Project.members))
        if not is_admin:
            stmt = stmt.outerjoin(ProjectMember, ProjectMember.project_id == Project.id).where(
                or_(
                    Project.owner_id == user_id,
                    ProjectMember.user_id == user_id,
                    Project.visibility == "organization",
                )
            )
        if status_filter:
            stmt = stmt.where(Project.status == status_filter)
        if search:
            like = f"%{search.strip()}%"
            stmt = stmt.where(or_(Project.name.ilike(like), Project.description.ilike(like)))
        stmt = stmt.distinct().order_by(Project.updated_at.desc())
        return (await self.session.execute(stmt)).scalars().all()

    async def get_project(self, project_id: str) -> Project | None:
        stmt = (
            select(Project)
            .where(Project.id == project_id)
            .options(selectinload(Project.members))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_project_member(self, project_id: str, user_id: str) -> ProjectMember | None:
        stmt = select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def count_projects(self) -> int:
        res = await self.session.execute(select(func.count(Project.id)))
        return int(res.scalar_one())
