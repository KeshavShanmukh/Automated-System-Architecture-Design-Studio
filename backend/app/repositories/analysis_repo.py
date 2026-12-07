"""Analysis, dependencies, recommendations, codebase scans, docs, and governance repository."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.analysis import (
    AnalysisResult,
    ArchitectureIssue,
    CodebaseScan,
    DependencyRecord,
    DocumentationRecord,
    Recommendation,
)
from app.models.governance import AuditLog, BackgroundJob, Notification


class AnalysisRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_analysis_full(self, analysis_id: str) -> AnalysisResult | None:
        stmt = (
            select(AnalysisResult)
            .where(AnalysisResult.id == analysis_id)
            .options(selectinload(AnalysisResult.issues))
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_project_analyses(self, project_id: str) -> Sequence[AnalysisResult]:
        stmt = (
            select(AnalysisResult)
            .where(AnalysisResult.project_id == project_id)
            .options(selectinload(AnalysisResult.issues))
            .order_by(AnalysisResult.created_at.desc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def replace_diagram_dependencies(
        self, diagram_id: str, records: list[DependencyRecord]
    ) -> None:
        await self.session.execute(delete(DependencyRecord).where(DependencyRecord.diagram_id == diagram_id))
        for rec in records:
            self.session.add(rec)
        await self.session.flush()

    async def list_dependencies(self, project_id: str, diagram_id: str | None = None) -> Sequence[DependencyRecord]:
        stmt = select(DependencyRecord).where(DependencyRecord.project_id == project_id)
        if diagram_id:
            stmt = stmt.where(DependencyRecord.diagram_id == diagram_id)
        return (await self.session.execute(stmt)).scalars().all()

    async def list_recommendations(self, project_id: str) -> Sequence[Recommendation]:
        stmt = (
            select(Recommendation)
            .where(Recommendation.project_id == project_id)
            .order_by(Recommendation.created_at.desc(), Recommendation.fit_score.desc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def list_codebase_scans(self, project_id: str) -> Sequence[CodebaseScan]:
        stmt = (
            select(CodebaseScan)
            .where(CodebaseScan.project_id == project_id)
            .order_by(CodebaseScan.created_at.desc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def get_codebase_scan(self, scan_id: str) -> CodebaseScan | None:
        return await self.session.get(CodebaseScan, scan_id)

    async def list_documentation(self, project_id: str) -> Sequence[DocumentationRecord]:
        stmt = (
            select(DocumentationRecord)
            .where(DocumentationRecord.project_id == project_id)
            .order_by(DocumentationRecord.created_at.desc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def get_documentation(self, doc_id: str) -> DocumentationRecord | None:
        return await self.session.get(DocumentationRecord, doc_id)

    async def list_audit_logs(self, limit: int = 100, action: str | None = None) -> Sequence[AuditLog]:
        stmt = select(AuditLog)
        if action:
            stmt = stmt.where(AuditLog.action == action)
        stmt = stmt.order_by(AuditLog.created_at.desc()).limit(limit)
        return (await self.session.execute(stmt)).scalars().all()

    async def list_project_activity(self, project_id: str, limit: int = 50) -> Sequence[AuditLog]:
        stmt = (
            select(AuditLog)
            .where(AuditLog.resource_id == project_id)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def list_notifications(self, user_id: str, limit: int = 30) -> Sequence[Notification]:
        stmt = (
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def list_jobs(self, project_id: str | None = None, limit: int = 50) -> Sequence[BackgroundJob]:
        stmt = select(BackgroundJob)
        if project_id:
            stmt = stmt.where(BackgroundJob.project_id == project_id)
        stmt = stmt.order_by(BackgroundJob.created_at.desc()).limit(limit)
        return (await self.session.execute(stmt)).scalars().all()

    async def count_open_critical_issues(self) -> int:
        stmt = select(func.count(ArchitectureIssue.id)).where(
            ArchitectureIssue.severity.in_(["critical", "high"]),
            ArchitectureIssue.status == "open",
        )
        return int((await self.session.execute(stmt)).scalar_one())
