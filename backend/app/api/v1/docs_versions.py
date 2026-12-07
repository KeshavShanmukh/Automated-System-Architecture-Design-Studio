"""Documentation Generation, Export (MD/JSON/PDF), and Architecture Version Control Router."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, require_permissions
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.repositories.analysis_repo import AnalysisRepository
from app.repositories.architecture_repo import ArchitectureRepository
from app.schemas.architecture import DocumentationGenerateRequest, VersionCreateRequest
from app.services.analysis_service import AnalysisOrchestrationService
from app.services.version_service import VersionService
from app.services.workspace_service import WorkspaceService

router = APIRouter(tags=["Documentation & Versioning"])


@router.post("/projects/{project_id}/docs/generate", status_code=status.HTTP_201_CREATED)
async def generate_doc(
    project_id: str,
    payload: DocumentationGenerateRequest,
    ctx: CurrentContext = Depends(require_permissions("docs:generate")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    doc = await AnalysisOrchestrationService(db).generate_document(
        project_id=project_id,
        user_id=ctx.user.id,
        doc_type=payload.doc_type,
        fmt=payload.format,
        title_override=payload.title,
        diagram_id=payload.diagram_id,
    )
    return {
        "id": doc.id,
        "doc_type": doc.doc_type,
        "title": doc.title,
        "format": doc.format,
        "content_text": doc.content_text,
        "created_at": doc.created_at,
    }


@router.get("/projects/{project_id}/docs")
async def list_docs(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    rows = await AnalysisRepository(db).list_documentation(project_id)
    return [
        {
            "id": d.id,
            "doc_type": d.doc_type,
            "title": d.title,
            "format": d.format,
            "content_text": d.content_text,
            "created_at": d.created_at,
        }
        for d in rows
    ]


@router.get("/docs/{doc_id}/export")
async def export_doc(
    doc_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    doc = await AnalysisRepository(db).get_documentation(doc_id)
    if not doc:
        raise NotFoundError("Documentation record")
    await WorkspaceService(db).require_project_access(doc.project_id, ctx.user.id, ctx.is_admin, write=False)

    if doc.format == "pdf" and doc.file_path and Path(doc.file_path).exists():
        return FileResponse(
            doc.file_path,
            media_type="application/pdf",
            filename=f"{doc.doc_type}_{doc.id[:8]}.pdf",
        )
    media = "application/json" if doc.format == "json" else "text/markdown"
    ext = "json" if doc.format == "json" else "md"
    return Response(
        content=doc.content_text,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{doc.doc_type}_{doc.id[:8]}.{ext}"'},
    )


@router.post("/projects/{project_id}/versions", status_code=status.HTTP_201_CREATED)
async def create_version(
    project_id: str,
    payload: VersionCreateRequest,
    ctx: CurrentContext = Depends(require_permissions("version:manage")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=True)
    ver = await VersionService(db).create_snapshot(
        project_id, ctx.user.id, payload.change_summary, payload.tag, payload.diagram_id
    )
    return {
        "id": ver.id,
        "version_number": ver.version_number,
        "tag": ver.tag,
        "change_summary": ver.change_summary,
        "created_at": ver.created_at,
    }


@router.get("/projects/{project_id}/versions")
async def list_versions(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    rows = await ArchitectureRepository(db).list_versions(project_id)
    return [
        {
            "id": v.id,
            "version_number": v.version_number,
            "tag": v.tag,
            "change_summary": v.change_summary,
            "diagram_count": len(v.snapshot_json.get("diagrams", [])),
            "created_at": v.created_at,
        }
        for v in rows
    ]


@router.get("/versions/compare")
async def compare_versions(
    version_a_id: str,
    version_b_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    return await VersionService(db).compare_versions(version_a_id, version_b_id)


@router.post("/versions/{version_id}/restore")
async def restore_version(
    version_id: str,
    ctx: CurrentContext = Depends(require_permissions("version:manage")),
    db: AsyncSession = Depends(get_db),
):
    ver = await ArchitectureRepository(db).get_version(version_id)
    if not ver:
        raise NotFoundError("Architecture version")
    await WorkspaceService(db).require_project_access(ver.project_id, ctx.user.id, ctx.is_admin, write=True)
    restored = await VersionService(db).restore_version(version_id, ctx.user.id)
    return {"restored_version": restored.version_number, "project_id": restored.project_id}
