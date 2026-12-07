"""Architecture Decision Records API router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, require_permissions
from app.db.session import get_db
from app.models.decisions import ArchitectureDecision
from app.schemas.decisions import (
    DecisionCreate,
    DecisionOut,
    DecisionStats,
    DecisionStatusChange,
    DecisionUpdate,
)
from app.services.audit_service import AuditService
from app.services.decision_service import DecisionService, render_log, render_markdown
from app.services.workspace_service import WorkspaceService

router = APIRouter(tags=["Architecture Decisions"])


def _out(d: ArchitectureDecision) -> DecisionOut:
    return DecisionOut(
        id=d.id,
        project_id=d.project_id,
        number=d.number,
        title=d.title,
        status=d.status,  # type: ignore[arg-type]
        context=d.context,
        decision=d.decision,
        consequences=d.consequences,
        tags=list(d.tags_json or []),
        supersedes_id=d.supersedes_id,
        created_by=d.created_by,
        created_at=d.created_at,
        updated_at=d.updated_at,
    )


async def _project(db: AsyncSession, ctx: CurrentContext, project_id: str, write: bool):
    return await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=write)


@router.get("/projects/{project_id}/decisions", response_model=list[DecisionOut])
async def list_decisions(
    project_id: str,
    status_filter: str | None = None,
    tag: str | None = None,
    search: str | None = None,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    await _project(db, ctx, project_id, write=False)
    items = await DecisionService(db).list(project_id, status_filter, tag, search)
    return [_out(d) for d in items]


@router.post("/projects/{project_id}/decisions", response_model=DecisionOut, status_code=status.HTTP_201_CREATED)
async def create_decision(
    project_id: str,
    payload: DecisionCreate,
    ctx: CurrentContext = Depends(require_permissions("project:write")),
    db: AsyncSession = Depends(get_db),
):
    await _project(db, ctx, project_id, write=True)
    adr = await DecisionService(db).create(project_id, ctx.user.id, payload.model_dump())
    await AuditService(db).log("adr.create", "architecture_decision", adr.id, actor_user_id=ctx.user.id)
    await db.commit()
    return _out(adr)


@router.get("/projects/{project_id}/decisions/stats", response_model=DecisionStats)
async def decision_stats(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    await _project(db, ctx, project_id, write=False)
    return DecisionStats(**await DecisionService(db).stats(project_id))


@router.get("/projects/{project_id}/decisions/export")
async def export_decision_log(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    await _project(db, ctx, project_id, write=False)
    body = render_log(await DecisionService(db).list(project_id))
    return Response(body, media_type="text/markdown; charset=utf-8")


@router.get("/projects/{project_id}/decisions/{decision_id}", response_model=DecisionOut)
async def get_decision(
    project_id: str,
    decision_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    await _project(db, ctx, project_id, write=False)
    return _out(await DecisionService(db).get(project_id, decision_id))


@router.get("/projects/{project_id}/decisions/{decision_id}/export")
async def export_decision(
    project_id: str,
    decision_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    await _project(db, ctx, project_id, write=False)
    adr = await DecisionService(db).get(project_id, decision_id)
    return Response(render_markdown(adr), media_type="text/markdown; charset=utf-8")


@router.patch("/projects/{project_id}/decisions/{decision_id}", response_model=DecisionOut)
async def update_decision(
    project_id: str,
    decision_id: str,
    payload: DecisionUpdate,
    ctx: CurrentContext = Depends(require_permissions("project:write")),
    db: AsyncSession = Depends(get_db),
):
    await _project(db, ctx, project_id, write=True)
    adr = await DecisionService(db).update(project_id, decision_id, payload.model_dump())
    await AuditService(db).log("adr.update", "architecture_decision", adr.id, actor_user_id=ctx.user.id)
    await db.commit()
    return _out(adr)


@router.post("/projects/{project_id}/decisions/{decision_id}/status", response_model=DecisionOut)
async def change_decision_status(
    project_id: str,
    decision_id: str,
    payload: DecisionStatusChange,
    ctx: CurrentContext = Depends(require_permissions("project:write")),
    db: AsyncSession = Depends(get_db),
):
    await _project(db, ctx, project_id, write=True)
    adr = await DecisionService(db).change_status(project_id, decision_id, payload.status)
    await AuditService(db).log(
        "adr.status", "architecture_decision", adr.id, actor_user_id=ctx.user.id, details={"status": adr.status}
    )
    await db.commit()
    return _out(adr)


@router.delete("/projects/{project_id}/decisions/{decision_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_decision(
    project_id: str,
    decision_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:write")),
    db: AsyncSession = Depends(get_db),
):
    await _project(db, ctx, project_id, write=True)
    await DecisionService(db).delete(project_id, decision_id)
    await AuditService(db).log("adr.delete", "architecture_decision", decision_id, actor_user_id=ctx.user.id)
    await db.commit()
