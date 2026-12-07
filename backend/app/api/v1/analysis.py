"""Architecture Analysis, Dependency Explorer, Pattern Recommendations, and Codebase Analyzer Router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, require_permissions
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.analysis import ArchitectureIssue
from app.repositories.analysis_repo import AnalysisRepository
from app.repositories.architecture_repo import ArchitectureRepository
from app.schemas.architecture import (
    GitHubScanRequest,
    IssueStatusUpdate,
    LocalCodebaseScanRequest,
    RecommendationInput,
)
from app.services.analysis_service import AnalysisOrchestrationService
from app.services.workspace_service import WorkspaceService

router = APIRouter(tags=["Analysis, Dependencies, Recommendations & Codebase"])


def _serialize_analysis(a) -> dict:
    return {
        "id": a.id,
        "project_id": a.project_id,
        "diagram_id": a.diagram_id,
        "source_type": a.source_type,
        "health_score": a.health_score,
        "risk_level": a.risk_level,
        "metrics": a.metrics_json,
        "summary": a.summary,
        "created_at": a.created_at,
        "issues": [
            {
                "id": i.id,
                "rule_code": i.rule_code,
                "category": i.category,
                "severity": i.severity,
                "title": i.title,
                "description": i.description,
                "affected_components": i.affected_components_json,
                "remediation": i.remediation,
                "status": i.status,
            }
            for i in a.issues
        ],
    }


@router.post("/diagrams/{diagram_id}/analyze", status_code=status.HTTP_201_CREATED)
async def analyze_diagram(
    diagram_id: str,
    ctx: CurrentContext = Depends(require_permissions("analysis:run")),
    db: AsyncSession = Depends(get_db),
):
    diag = await ArchitectureRepository(db).get_diagram_full(diagram_id)
    if not diag:
        raise NotFoundError("Architecture diagram")
    await WorkspaceService(db).require_project_access(diag.project_id, ctx.user.id, ctx.is_admin, write=False)
    res = await AnalysisOrchestrationService(db).run_diagram_analysis(diagram_id, ctx.user.id)
    return _serialize_analysis(res)


@router.get("/projects/{project_id}/analyses")
async def list_project_analyses(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    rows = await AnalysisRepository(db).list_project_analyses(project_id)
    return [_serialize_analysis(a) for a in rows]


@router.get("/analyses/compare")
async def compare_analyses(
    before_id: str,
    after_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    return await AnalysisOrchestrationService(db).compare_analyses(before_id, after_id)


@router.patch("/issues/{issue_id}")
async def update_issue_status(
    issue_id: str,
    payload: IssueStatusUpdate,
    ctx: CurrentContext = Depends(require_permissions("analysis:run")),
    db: AsyncSession = Depends(get_db),
):
    issue = await db.get(ArchitectureIssue, issue_id)
    if not issue:
        raise NotFoundError("Architecture issue")
    issue.status = payload.status
    await db.commit()
    return {"id": issue.id, "status": issue.status}


@router.get("/diagrams/{diagram_id}/dependencies")
async def explore_dependencies(
    diagram_id: str,
    ctx: CurrentContext = Depends(require_permissions("diagram:read")),
    db: AsyncSession = Depends(get_db),
):
    diag = await ArchitectureRepository(db).get_diagram_full(diagram_id)
    if not diag:
        raise NotFoundError("Architecture diagram")
    await WorkspaceService(db).require_project_access(diag.project_id, ctx.user.id, ctx.is_admin, write=False)
    return await AnalysisOrchestrationService(db).compute_dependency_explorer(diagram_id)


@router.post("/recommendations/evaluate")
async def evaluate_recommendations(
    payload: RecommendationInput,
    ctx: CurrentContext = Depends(require_permissions("recommendation:run")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(payload.project_id, ctx.user.id, ctx.is_admin, write=False)
    saved = await AnalysisOrchestrationService(db).evaluate_and_save_recommendations(payload.model_dump(), ctx.user.id)
    return [
        {
            "id": r.id,
            "pattern_name": r.pattern_name,
            "fit_score": r.fit_score,
            "reasons": r.reasons_json,
            "advantages": r.advantages_json,
            "disadvantages": r.disadvantages_json,
            "tradeoffs": r.tradeoffs_json,
            "created_at": r.created_at,
        }
        for r in saved
    ]


@router.get("/projects/{project_id}/recommendations")
async def list_recommendations(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    rows = await AnalysisRepository(db).list_recommendations(project_id)
    return [
        {
            "id": r.id,
            "pattern_name": r.pattern_name,
            "fit_score": r.fit_score,
            "reasons": r.reasons_json,
            "advantages": r.advantages_json,
            "disadvantages": r.disadvantages_json,
            "tradeoffs": r.tradeoffs_json,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/projects/{project_id}/codebase/upload-zip", status_code=status.HTTP_201_CREATED)
async def upload_codebase_zip(
    project_id: str,
    file: UploadFile = File(...),
    ctx: CurrentContext = Depends(require_permissions("analysis:run")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=True)
    raw = await file.read()
    scan = await AnalysisOrchestrationService(db).scan_zip_codebase(
        project_id, ctx.user.id, file.filename or "upload.zip", raw
    )
    return {
        "id": scan.id,
        "source_label": scan.source_label,
        "scan_mode": scan.scan_mode,
        "total_files": scan.total_files,
        "total_loc": scan.total_loc,
        "languages": scan.languages_json,
        "report": scan.report_json,
        "created_at": scan.created_at,
    }


@router.post("/projects/{project_id}/codebase/scan-local", status_code=status.HTTP_201_CREATED)
async def scan_local_codebase(
    project_id: str,
    payload: LocalCodebaseScanRequest,
    ctx: CurrentContext = Depends(require_permissions("analysis:run")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=True)
    scan = await AnalysisOrchestrationService(db).scan_local_codebase(project_id, ctx.user.id, payload.local_path)
    return {
        "id": scan.id,
        "source_label": scan.source_label,
        "scan_mode": scan.scan_mode,
        "total_files": scan.total_files,
        "total_loc": scan.total_loc,
        "languages": scan.languages_json,
        "report": scan.report_json,
        "created_at": scan.created_at,
    }


@router.get("/projects/{project_id}/codebase/scans")
async def list_codebase_scans(
    project_id: str,
    ctx: CurrentContext = Depends(require_permissions("project:read")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=False)
    rows = await AnalysisRepository(db).list_codebase_scans(project_id)
    return [
        {
            "id": s.id,
            "source_label": s.source_label,
            "scan_mode": s.scan_mode,
            "total_files": s.total_files,
            "total_loc": s.total_loc,
            "languages": s.languages_json,
            "report": s.report_json,
            "created_at": s.created_at,
        }
        for s in rows
    ]


@router.post("/codebase/scans/{scan_id}/to-diagram", status_code=status.HTTP_201_CREATED)
async def codebase_scan_to_diagram(
    scan_id: str,
    name: str | None = None,
    ctx: CurrentContext = Depends(require_permissions("diagram:write")),
    db: AsyncSession = Depends(get_db),
):
    scan = await AnalysisRepository(db).get_codebase_scan(scan_id)
    if not scan:
        raise NotFoundError("Codebase scan")
    await WorkspaceService(db).require_project_access(scan.project_id, ctx.user.id, ctx.is_admin, write=True)
    diag = await AnalysisOrchestrationService(db).scan_to_diagram(scan_id, ctx.user.id, name)
    return {"diagram_id": diag.id, "name": diag.name, "component_count": len(diag.components)}


@router.post("/projects/{project_id}/codebase/scan-github", status_code=status.HTTP_201_CREATED)
async def scan_github_codebase(
    project_id: str,
    payload: GitHubScanRequest,
    ctx: CurrentContext = Depends(require_permissions("analysis:run")),
    db: AsyncSession = Depends(get_db),
):
    await WorkspaceService(db).require_project_access(project_id, ctx.user.id, ctx.is_admin, write=True)
    scan = await AnalysisOrchestrationService(db).scan_github_codebase(project_id, ctx.user.id, payload.repo, payload.ref)
    return {
        "id": scan.id,
        "source_label": scan.source_label,
        "scan_mode": scan.scan_mode,
        "total_files": scan.total_files,
        "total_loc": scan.total_loc,
        "languages": scan.languages_json,
        "report": scan.report_json,
        "created_at": scan.created_at,
    }
