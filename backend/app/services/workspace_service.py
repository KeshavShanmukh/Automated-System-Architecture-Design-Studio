"""Organization and project workspace business service."""

from __future__ import annotations

import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError, ValidationDomainError
from app.models.architecture import ArchitectureComponent, ArchitectureConnection, ArchitectureDiagram
from app.models.workspace import Organization, OrganizationMember, Project, ProjectMember
from app.repositories.auth_repo import AuthRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.security.sanitizer import sanitize_text
from app.services.audit_service import AuditService


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug[:100] or "project"


class WorkspaceService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = WorkspaceRepository(session)
        self.auth_repo = AuthRepository(session)
        self.audit = AuditService(session)

    async def create_organization(self, user_id: str, name: str, slug: str | None, description: str) -> Organization:
        clean_name = sanitize_text(name, 150)
        final_slug = _slugify(slug or clean_name)
        if await self.repo.get_organization_by_slug(final_slug):
            raise ConflictError("Organization slug already exists.", code="ORG_SLUG_EXISTS")

        org = Organization(
            name=clean_name,
            slug=final_slug,
            description=sanitize_text(description, 2000),
            created_by=user_id,
        )
        self.session.add(org)
        await self.session.flush()

        role = await self.auth_repo.get_role_by_name("admin")
        if role:
            self.session.add(OrganizationMember(organization_id=org.id, user_id=user_id, role_id=role.id))

        await self.audit.log("organization.created", "organization", org.id, actor_user_id=user_id, organization_id=org.id)
        await self.session.commit()
        return org

    async def create_project(
        self,
        user_id: str,
        name: str,
        description: str,
        organization_id: str | None,
        visibility: str,
        architecture_pattern: str,
    ) -> Project:
        clean_name = sanitize_text(name, 160)
        base_slug = _slugify(clean_name)
        existing = await self.repo.list_projects_for_user(user_id, is_admin=True)
        owner_slugs = {p.slug for p in existing if p.owner_id == user_id}
        slug = base_slug
        counter = 2
        while slug in owner_slugs:
            slug = f"{base_slug}-{counter}"
            counter += 1

        proj = Project(
            organization_id=organization_id,
            owner_id=user_id,
            name=clean_name,
            slug=slug,
            description=sanitize_text(description, 4000),
            visibility=visibility,
            architecture_pattern=sanitize_text(architecture_pattern, 80) or "unspecified",
        )
        self.session.add(proj)
        await self.session.flush()

        role = await self.auth_repo.get_role_by_name("software_architect")
        if role:
            self.session.add(ProjectMember(project_id=proj.id, user_id=user_id, role_id=role.id))

        await self.audit.log("project.created", "project", proj.id, actor_user_id=user_id, details={"name": proj.name})
        await self.session.commit()
        return proj

    async def require_project_access(self, project_id: str, user_id: str, is_admin: bool, write: bool = False) -> Project:
        proj = await self.repo.get_project(project_id)
        if not proj:
            raise NotFoundError("Project")
        if is_admin or proj.owner_id == user_id:
            return proj
        member = await self.repo.get_project_member(project_id, user_id)
        if member:
            if write:
                role = await self.auth_repo.session.get(type(member).role_id.property.parent.class_, member.role_id) if False else None
                _ = role
                # Viewer role cannot mutate
                from app.models.auth import Role
                r = await self.session.get(Role, member.role_id)
                if r and r.name == "viewer":
                    raise AuthorizationError("Viewer role does not permit modifying this project.")
            return proj
        if not write and proj.visibility in {"organization", "public"}:
            return proj
        raise AuthorizationError("You do not have access to this project.")

    async def update_project(self, project: Project, user_id: str, **updates) -> Project:
        for field in ("name", "description", "visibility", "architecture_pattern", "status"):
            val = updates.get(field)
            if val is not None:
                setattr(project, field, sanitize_text(val, 4000) if isinstance(val, str) else val)
        await self.audit.log("project.updated", "project", project.id, actor_user_id=user_id, details=updates)
        await self.session.commit()
        await self.session.refresh(project)
        return project

    async def duplicate_project(self, source_project: Project, user_id: str) -> Project:
        copy = await self.create_project(
            user_id=user_id,
            name=f"{source_project.name} (Copy)",
            description=source_project.description,
            organization_id=source_project.organization_id,
            visibility=source_project.visibility,
            architecture_pattern=source_project.architecture_pattern,
        )
        from app.repositories.architecture_repo import ArchitectureRepository

        arch_repo = ArchitectureRepository(self.session)
        diagrams = await arch_repo.list_diagrams(source_project.id)
        for d in diagrams:
            full = await arch_repo.get_diagram_full(d.id)
            if not full:
                continue
            new_d = ArchitectureDiagram(
                project_id=copy.id,
                name=full.name,
                diagram_type=full.diagram_type,
                description=full.description,
                viewport_json=full.viewport_json,
                layers_json=full.layers_json,
                created_by=user_id,
            )
            self.session.add(new_d)
            await self.session.flush()
            id_map: dict[str, str] = {}
            for comp in full.components:
                new_c = ArchitectureComponent(
                    diagram_id=new_d.id,
                    component_type=comp.component_type,
                    name=comp.name,
                    layer=comp.layer,
                    x=comp.x,
                    y=comp.y,
                    width=comp.width,
                    height=comp.height,
                    properties_json=comp.properties_json,
                    metadata_json=comp.metadata_json,
                )
                self.session.add(new_c)
                await self.session.flush()
                id_map[comp.id] = new_c.id
            for conn in full.connections:
                if conn.source_component_id in id_map and conn.target_component_id in id_map:
                    self.session.add(
                        ArchitectureConnection(
                            diagram_id=new_d.id,
                            source_component_id=id_map[conn.source_component_id],
                            target_component_id=id_map[conn.target_component_id],
                            label=conn.label,
                            protocol=conn.protocol,
                            direction=conn.direction,
                            relationship_type=conn.relationship_type,
                            properties_json=conn.properties_json,
                        )
                    )
        await self.audit.log("project.duplicated", "project", copy.id, actor_user_id=user_id, details={"source": source_project.id})
        await self.session.commit()
        return copy

    async def add_member(self, project: Project, actor_user_id: str, identifier: str, role_name: str) -> ProjectMember:
        target = await self.auth_repo.get_user_by_identifier(identifier)
        if not target:
            raise NotFoundError("Target user")
        role = await self.auth_repo.get_role_by_name(role_name)
        if not role:
            raise ValidationDomainError(f"Unknown role: {role_name}", code="UNKNOWN_ROLE")
        existing = await self.repo.get_project_member(project.id, target.id)
        if existing:
            existing.role_id = role.id
            member = existing
        else:
            member = ProjectMember(project_id=project.id, user_id=target.id, role_id=role.id)
            self.session.add(member)
        await self.audit.log(
            "project.member_added",
            "project",
            project.id,
            actor_user_id=actor_user_id,
            details={"member_user_id": target.id, "role": role_name},
        )
        await self.audit.notify(
            target.id,
            "Added to Project",
            f"You have been added to project '{project.name}' as {role.display_name}.",
            link=f"/projects/{project.id}",
        )
        await self.session.commit()
        return member
