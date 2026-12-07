"""Organizations and Project Workspace API router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, require_permissions
from app.core.exceptions import AuthorizationError
from app.db.session import get_db
from app.models.auth import Role, User
from app.repositories.analysis_repo import AnalysisRepository
from app.repositories.architecture_repo import ArchitectureRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.schemas.workspace import (
    OrganizationCreate,
    OrganizationOut,
    ProjectCreate,
    ProjectImportRequest,
    ProjectMemberAdd,
    ProjectMemberOut,
    ProjectOut,
    ProjectUpdate,
)
from app.services.analysis_service import AnalysisOrchestrationService
from app.services.audit_service import AuditService
from app.services.workspace_service import WorkspaceService

router = APIRouter(tags=["Organizations & Projects"])


def _to_project_out(p) -> ProjectOut:
    return ProjectOut(
        id=p.id,
        organization_id=p.organization_id,
        owner_id=p.owner_id,
        name=p.name,
        slug=p.slug,
        description=p.description,
        status=p.status,
        visibility=p.visibility,
        architecture_pattern=p.architecture_pattern,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.get("/organizations", response_model=list[OrganizationOut])
async def list_organizations(
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    orgs = await WorkspaceRepository(db).list_organizations_for_user(ctx.user.id, ctx.is_admin)
    return [
        OrganizationOut(id=o.id, name=o.name, slug=o.slug, description=o.description, created_at=o.created_at)
        for o in orgs
    ]


@router.post("/organizations", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
async def create_organization(
    payload: OrganizationCreate,
    ctx: CurrentContext = Depends(require_permissions("org:manage")),
    db: AsyncSession = Depends(get_db),
):
    org = await WorkspaceService(db).create_organization(ctx.user.id, payload.name, payload.slug, payload.description)
    return OrganizationOut(id=org.id, name=org.name, slug=org.slug, description=org.description, created_at=org.created_at)


@router.get("/projects", response_model=list[ProjectOut])
async def list_projects(
    status_filter: str | None = None,
    search: str | None = None,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    projs = await WorkspaceRepository(db).list_projects_for_user(ctx.user.id, ctx.is_admin, status_filter, search)
    return [_to_project_out(p) for p in projs]


@router.post("/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    ctx: CurrentContext = Depends(require_permissions("project:write")),
    db: AsyncSession = Depends(get_db),
):
    proj = await WorkspaceService(db).create_project(
        user_id=ctx.user.id,
        name=payload.name,
        description=payload.description,
        organization_id=payload.organization_id,
        visibility=payload.visibility,
        architecture_pattern=payload.architecture_pattern,
    )
    return _to_project_out(proj)


@router.get("/projects/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    proj = await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    return _to_project_out(proj)


@router.patch("/projects/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: str,
    payload: ProjectUpdate,
    ctx: CurrentContext = Depends(require_permissions("project:write")),
    db: AsyncSession = Depends(get_db),
):
    svc = WorkspaceService(db)
    proj = await svc.require_project_access(project_id, ctx.user.id, ctx.is_admin, write=True)
    updated = await svc.update_project(proj, ctx.user.id, **payload.model_dump(exclude_unset=True))
    return _to_project_out(updated)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:write")),
    db: AsyncSession = Depends(get_db),
):
    svc = WorkspaceService(db)
    proj = await svc.require_project_access(project_id, ctx.user.id, ctx.is_admin, write=True)
    if not ctx.is_admin and proj.owner_id != ctx.user.id:
        raise AuthorizationError("Only the project owner or an administrator may delete a project.")
    await AuditService(db).log("project.deleted", "project", proj.id, actor_user_id=ctx.user.id)
    await db.delete(proj)
    await db.commit()


@router.post("/projects/{project_id}/duplicate", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def duplicate_project(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:write")),
    db: AsyncSession = Depends(get_db),
):
    svc = WorkspaceService(db)
    proj = await svc.require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    copy = await svc.duplicate_project(proj, ctx.user.id)
    return _to_project_out(copy)


@router.get("/projects/{project_id}/export")
async def export_project_bundle(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    proj = await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    arch_repo = ArchitectureRepository(db)
    diags = []
    for d in await arch_repo.list_diagrams(proj.id):
        full = await arch_repo.get_diagram_full(d.id)
        if not full:
            continue
        diags.append(
            {
                "name": full.name,
                "diagram_type": full.diagram_type,
                "description": full.description,
                "components": [
                    {
                        "id": c.id,
                        "component_type": c.component_type,
                        "name": c.name,
                        "layer": c.layer,
                        "x": c.x,
                        "y": c.y,
                        "width": c.width,
                        "height": c.height,
                        "properties_json": c.properties_json,
                        "metadata_json": c.metadata_json,
                    }
                    for c in full.components
                ],
                "connections": [
                    {
                        "source_component_id": e.source_component_id,
                        "target_component_id": e.target_component_id,
                        "label": e.label,
                        "protocol": e.protocol,
                        "direction": e.direction,
                        "relationship_type": e.relationship_type,
                    }
                    for e in full.connections
                ],
            }
        )
    return {
        "schema_version": "1.0",
        "project": {
            "name": proj.name,
            "description": proj.description,
            "architecture_pattern": proj.architecture_pattern,
            "visibility": proj.visibility,
        },
        "diagrams": diags,
    }


@router.post("/projects/import", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def import_project_bundle(
    payload: ProjectImportRequest,
    ctx: CurrentContext = Depends(require_permissions("project:write")),
    db: AsyncSession = Depends(get_db),
):
    bundle = payload.bundle
    pinfo = bundle.get("project", {})
    proj = await WorkspaceService(db).create_project(
        user_id=ctx.user.id,
        name=pinfo.get("name", "Imported Architecture Project"),
        description=pinfo.get("description", ""),
        organization_id=None,
        visibility=pinfo.get("visibility", "private"),
        architecture_pattern=pinfo.get("architecture_pattern", "unspecified"),
    )
    orch = AnalysisOrchestrationService(db)
    for diag_data in bundle.get("diagrams", []):
        await orch.create_diagram_from_payload(proj.id, ctx.user.id, diag_data)
    return _to_project_out(proj)


@router.get("/projects/{project_id}/members", response_model=list[ProjectMemberOut])
async def list_project_members(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    proj = await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    out: list[ProjectMemberOut] = []
    for m in proj.members:
        u = await db.get(User, m.user_id)
        r = await db.get(Role, m.role_id)
        if u and r:
            out.append(
                ProjectMemberOut(
                    user_id=u.id,
                    username=u.username,
                    email=u.email,
                    full_name=u.full_name,
                    role_name=r.name,
                    added_at=m.added_at,
                )
            )
    return out


@router.post("/projects/{project_id}/members", status_code=status.HTTP_201_CREATED)
async def add_project_member(
    project_id: str,
    payload: ProjectMemberAdd,
    ctx: CurrentContext = Depends(require_permissions("project:members")),
    db: AsyncSession = Depends(get_db),
):
    svc = WorkspaceService(db)
    proj = await svc.require_project_access(project_id, ctx.user.id, ctx.is_admin, write=True)
    member = await svc.add_member(proj, ctx.user.id, payload.identifier, payload.role_name)
    return {"project_id": member.project_id, "user_id": member.user_id}


@router.get("/projects/{project_id}/activity")
async def project_activity(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    logs = await AnalysisRepository(db).list_project_activity(project_id)
    return [
        {
            "id": l.id,
            "action": l.action,
            "resource_type": l.resource_type,
            "actor_user_id": l.actor_user_id,
            "details": l.details_json,
            "created_at": l.created_at,
        }
        for l in logs
    ]
