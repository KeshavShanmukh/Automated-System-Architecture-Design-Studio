"""Architecture Studio Diagrams, Canvas Persistence, Templates, Auto-Layout, and Generator Router."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, require_permissions
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.engines.diagram_gen.generator import STARTER_TEMPLATES
from app.models.architecture import ArchitectureComponent, ArchitectureConnection, ArchitectureDiagram
from app.repositories.architecture_repo import ArchitectureRepository
from app.schemas.architecture import (
    DiagramCanvasUpdate,
    DiagramCreate,
    DiagramFromTemplateRequest,
    DiagramGenerateRequest,
)
from app.security.sanitizer import sanitize_text
from app.services.analysis_service import AnalysisOrchestrationService
from app.services.audit_service import AuditService
from app.services.workspace_service import WorkspaceService

router = APIRouter(tags=["Architecture Diagrams & Studio"])


def _serialize_diagram(d: ArchitectureDiagram) -> dict:
    return {
        "id": d.id,
        "project_id": d.project_id,
        "name": d.name,
        "diagram_type": d.diagram_type,
        "description": d.description,
        "viewport_json": d.viewport_json,
        "layers_json": d.layers_json,
        "updated_at": d.updated_at,
        "components": [
            {
                "id": c.id,
                "parent_group_id": c.parent_group_id,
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
            for c in d.components
        ],
        "connections": [
            {
                "id": e.id,
                "source_component_id": e.source_component_id,
                "target_component_id": e.target_component_id,
                "label": e.label,
                "protocol": e.protocol,
                "direction": e.direction,
                "relationship_type": e.relationship_type,
                "properties_json": e.properties_json,
            }
            for e in d.connections
        ],
    }


@router.get("/templates")
async def list_templates():
    return [
        {
            "id": t["id"],
            "name": t["name"],
            "diagram_type": t["diagram_type"],
            "description": t["description"],
            "component_count": len(t["components"]),
        }
        for t in STARTER_TEMPLATES
    ]


@router.get("/projects/{project_id}/diagrams")
async def list_project_diagrams(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("diagram:read")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    rows = await ArchitectureRepository(db).list_diagrams(project_id)
    return [
        {
            "id": d.id,
            "project_id": d.project_id,
            "name": d.name,
            "diagram_type": d.diagram_type,
            "description": d.description,
            "updated_at": d.updated_at,
        }
        for d in rows
    ]


@router.post("/projects/{project_id}/diagrams", status_code=status.HTTP_201_CREATED)
async def create_diagram(
    project_id: str,
    payload: DiagramCreate,
    ctx: CurrentContext = Depends(require_permissions("diagram:write")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=True)
    diag = ArchitectureDiagram(
        project_id=project_id,
        name=sanitize_text(payload.name, 160),
        diagram_type=payload.diagram_type,
        description=sanitize_text(payload.description, 2000),
        created_by=ctx.user.id,
    )
    db.add(diag)
    await AuditService(db).log("diagram.created", "project", project_id, actor_user_id=ctx.user.id, details={"name": diag.name})
    await db.commit()
    full = await ArchitectureRepository(db).get_diagram_full(diag.id)
    assert full is not None
    return _serialize_diagram(full)


@router.post("/projects/{project_id}/diagrams/from-template", status_code=status.HTTP_201_CREATED)
async def create_diagram_from_template(
    project_id: str,
    payload: DiagramFromTemplateRequest,
    ctx: CurrentContext = Depends(require_permissions("diagram:write")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=True)
    diag = await AnalysisOrchestrationService(db).create_from_template(
        project_id, ctx.user.id, payload.template_id, payload.name
    )
    return _serialize_diagram(diag)


@router.post("/projects/{project_id}/diagrams/generate", status_code=status.HTTP_201_CREATED)
async def generate_diagram(
    project_id: str,
    payload: DiagramGenerateRequest,
    ctx: CurrentContext = Depends(require_permissions("diagram:write")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=True)
    diag = await AnalysisOrchestrationService(db).generate_diagram(project_id, ctx.user.id, payload.model_dump())
    return _serialize_diagram(diag)


@router.get("/diagrams/{diagram_id}")
async def get_diagram(
    diagram_id: str,
    ctx: CurrentContext = Depends(require_permissions("diagram:read")),
    db: AsyncSession = Depends(get_db),
):
    diag = await ArchitectureRepository(db).get_diagram_full(diagram_id)
    if not diag:
        raise NotFoundError("Architecture diagram")
    await WorkspaceService(db).require_project_access(diag.project_id, ctx.user.id, ctx.is_admin, write=False)
    return _serialize_diagram(diag)


@router.put("/diagrams/{diagram_id}/canvas")
async def save_diagram_canvas(
    diagram_id: str,
    payload: DiagramCanvasUpdate,
    ctx: CurrentContext = Depends(require_permissions("diagram:write")),
    db: AsyncSession = Depends(get_db),
):
    repo = ArchitectureRepository(db)
    diag = await repo.get_diagram_full(diagram_id)
    if not diag:
        raise NotFoundError("Architecture diagram")
    await WorkspaceService(db).require_project_access(diag.project_id, ctx.user.id, ctx.is_admin, write=True)

    if payload.name is not None:
        diag.name = sanitize_text(payload.name, 160)
    if payload.description is not None:
        diag.description = sanitize_text(payload.description, 2000)
    if payload.viewport_json is not None:
        diag.viewport_json = payload.viewport_json
    if payload.layers_json is not None:
        diag.layers_json = payload.layers_json

    id_map: dict[str, str] = {}
    comps: list[ArchitectureComponent] = []
    for c in payload.components:
        cid = c.id or str(uuid.uuid4())
        id_map[cid] = cid
        comps.append(
            ArchitectureComponent(
                id=cid,
                diagram_id=diag.id,
                parent_group_id=c.parent_group_id,
                component_type=c.component_type,
                name=sanitize_text(c.name, 160),
                layer=c.layer,
                x=c.x,
                y=c.y,
                width=c.width,
                height=c.height,
                properties_json=c.properties_json,
                metadata_json=c.metadata_json,
            )
        )

    conns: list[ArchitectureConnection] = []
    for e in payload.connections:
        if e.source_component_id in id_map and e.target_component_id in id_map:
            conns.append(
                ArchitectureConnection(
                    id=e.id or str(uuid.uuid4()),
                    diagram_id=diag.id,
                    source_component_id=e.source_component_id,
                    target_component_id=e.target_component_id,
                    label=sanitize_text(e.label, 160),
                    protocol=e.protocol,
                    direction=e.direction,
                    relationship_type=e.relationship_type,
                    properties_json=e.properties_json,
                )
            )

    await repo.replace_diagram_elements(diag.id, comps, conns)
    await AuditService(db).log("diagram.saved", "project", diag.project_id, actor_user_id=ctx.user.id, details={"diagram_id": diag.id})
    await db.commit()
    refreshed = await repo.get_diagram_full(diag.id)
    assert refreshed is not None
    return _serialize_diagram(refreshed)


@router.post("/diagrams/{diagram_id}/auto-layout")
async def auto_layout_diagram(
    diagram_id: str,
    ctx: CurrentContext = Depends(require_permissions("diagram:write")),
    db: AsyncSession = Depends(get_db),
):
    diag = await ArchitectureRepository(db).get_diagram_full(diagram_id)
    if not diag:
        raise NotFoundError("Architecture diagram")
    await WorkspaceService(db).require_project_access(diag.project_id, ctx.user.id, ctx.is_admin, write=True)
    updated = await AnalysisOrchestrationService(db).apply_auto_layout(diagram_id)
    return _serialize_diagram(updated)


@router.delete("/diagrams/{diagram_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_diagram(
    diagram_id: str,
    ctx: CurrentContext = Depends(require_permissions("diagram:write")),
    db: AsyncSession = Depends(get_db),
):
    diag = await ArchitectureRepository(db).get_diagram_full(diagram_id)
    if not diag:
        raise NotFoundError("Architecture diagram")
    await WorkspaceService(db).require_project_access(diag.project_id, ctx.user.id, ctx.is_admin, write=True)
    await db.delete(diag)
    await db.commit()
