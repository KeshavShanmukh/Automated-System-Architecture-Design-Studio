"""Orchestration service for architecture analysis, dependency mapping, recommendations, codebase scans, diagrams, and docs."""

from __future__ import annotations

import json
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.db.base import utcnow
from app.engines.analysis.engine import analyze_architecture, compare_analysis_reports
from app.engines.codebase.analyzer import analyze_codebase_directory
from app.engines.dependency.analyzer import analyze_dependencies
from app.engines.diagram_gen.generator import (
    auto_layout_components,
    codebase_report_to_diagram,
    generate_structured_diagram,
    instantiate_template,
)
from app.engines.doc_gen.generator import generate_documentation_content, render_pdf_from_markdown
from app.engines.recommendation.engine import evaluate_patterns
from app.integrations.github import download_repo_zip, parse_repo_ref
from app.models.analysis import (
    AnalysisResult,
    ArchitectureIssue,
    CodebaseScan,
    DependencyRecord,
    DocumentationRecord,
    Recommendation,
)
from app.models.architecture import ArchitectureComponent, ArchitectureConnection, ArchitectureDiagram
from app.models.governance import BackgroundJob
from app.repositories.analysis_repo import AnalysisRepository
from app.repositories.architecture_repo import ArchitectureRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.security.sanitizer import safe_extract_zip, sanitize_filename, sanitize_text
from app.services.audit_service import AuditService


class AnalysisOrchestrationService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.arch_repo = ArchitectureRepository(session)
        self.analysis_repo = AnalysisRepository(session)
        self.workspace_repo = WorkspaceRepository(session)
        self.audit = AuditService(session)
        self.settings = get_settings()

    def _serialize_diagram_elements(self, diag: ArchitectureDiagram) -> tuple[list[dict], list[dict]]:
        comps = [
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
            for c in diag.components
        ]
        conns = [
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
            for e in diag.connections
        ]
        return comps, conns

    async def run_diagram_analysis(self, diagram_id: str, user_id: str) -> AnalysisResult:
        diag = await self.arch_repo.get_diagram_full(diagram_id)
        if not diag:
            raise NotFoundError("Architecture diagram")

        comps, conns = self._serialize_diagram_elements(diag)
        report = analyze_architecture(comps, conns)
        dep_report = analyze_dependencies(comps, conns)

        analysis = AnalysisResult(
            project_id=diag.project_id,
            diagram_id=diag.id,
            source_type="diagram",
            health_score=report.health_score,
            risk_level=report.risk_level,
            metrics_json=report.metrics,
            summary=report.summary,
            created_by=user_id,
        )
        self.session.add(analysis)
        await self.session.flush()

        for issue in report.issues:
            self.session.add(
                ArchitectureIssue(
                    analysis_id=analysis.id,
                    rule_code=issue.rule_code,
                    category=issue.category,
                    severity=issue.severity,
                    title=issue.title,
                    description=issue.description,
                    affected_components_json=issue.affected_components,
                    remediation=issue.remediation,
                    status="open",
                )
            )

        dep_records = [
            DependencyRecord(
                project_id=diag.project_id,
                diagram_id=diag.id,
                source_name=edge.source_name,
                target_name=edge.target_name,
                dependency_type=edge.relationship_type,
                weight=1,
                depth=edge.depth,
                is_circular=edge.is_circular,
                risk_score=edge.risk_score,
                metadata_json={"protocol": edge.protocol},
            )
            for edge in dep_report.edge_metrics
        ]
        await self.analysis_repo.replace_diagram_dependencies(diag.id, dep_records)

        await self.audit.log(
            "analysis.executed",
            "diagram",
            diag.id,
            actor_user_id=user_id,
            details={"health_score": report.health_score, "issue_count": len(report.issues)},
        )
        await self.session.commit()
        loaded = await self.analysis_repo.get_analysis_full(analysis.id)
        assert loaded is not None
        return loaded

    async def compare_analyses(self, before_id: str, after_id: str) -> dict[str, Any]:
        b = await self.analysis_repo.get_analysis_full(before_id)
        a = await self.analysis_repo.get_analysis_full(after_id)
        if not b or not a:
            raise NotFoundError("Analysis result")
        return compare_analysis_reports(
            {
                "health_score": b.health_score,
                "issues": [{"rule_code": i.rule_code, "title": i.title} for i in b.issues],
            },
            {
                "health_score": a.health_score,
                "issues": [{"rule_code": i.rule_code, "title": i.title} for i in a.issues],
            },
        )

    async def compute_dependency_explorer(self, diagram_id: str) -> dict[str, Any]:
        diag = await self.arch_repo.get_diagram_full(diagram_id)
        if not diag:
            raise NotFoundError("Architecture diagram")
        comps, conns = self._serialize_diagram_elements(diag)
        rep = analyze_dependencies(comps, conns)
        return {
            "diagram_id": diag.id,
            "diagram_name": diag.name,
            "node_count": rep.node_count,
            "edge_count": rep.edge_count,
            "density": rep.density,
            "max_depth": rep.max_depth,
            "cycles": rep.cycles,
            "unused_components": rep.unused_components,
            "overall_coupling_index": rep.overall_coupling_index,
            "overall_risk_score": rep.overall_risk_score,
            "components": [vars(m) for m in rep.component_metrics],
            "edges": [vars(e) for e in rep.edge_metrics],
        }

    async def evaluate_and_save_recommendations(self, criteria: dict[str, Any], user_id: str) -> list[Recommendation]:
        project_id = criteria["project_id"]
        recs = evaluate_patterns(criteria)
        saved: list[Recommendation] = []
        for r in recs:
            rec = Recommendation(
                project_id=project_id,
                pattern_name=r.pattern_name,
                fit_score=r.fit_score,
                requirements_snapshot_json=criteria,
                reasons_json=r.reasons,
                advantages_json=r.advantages,
                disadvantages_json=r.disadvantages,
                tradeoffs_json=r.tradeoffs,
                created_by=user_id,
            )
            self.session.add(rec)
            saved.append(rec)
        await self.audit.log("recommendation.evaluated", "project", project_id, actor_user_id=user_id)
        await self.session.commit()
        return saved

    async def scan_zip_codebase(
        self, project_id: str, user_id: str, filename: str, raw_bytes: bytes
    ) -> CodebaseScan:
        if len(raw_bytes) > self.settings.max_upload_zip_bytes:
            raise ValidationDomainError("Uploaded ZIP exceeds maximum size limit.", code="ZIP_TOO_LARGE")

        job = BackgroundJob(
            project_id=project_id,
            created_by=user_id,
            job_type="codebase_zip_scan",
            status="running",
            progress_pct=10,
            payload_json={"filename": sanitize_filename(filename), "size_bytes": len(raw_bytes)},
            started_at=utcnow(),
        )
        self.session.add(job)
        await self.session.flush()

        tmp_root = Path(tempfile.mkdtemp(prefix="asads_scan_"))
        try:
            zip_file = tmp_root / sanitize_filename(filename)
            zip_file.write_bytes(raw_bytes)
            extract_dir = tmp_root / "extracted"
            safe_extract_zip(zip_file, extract_dir)
            job.progress_pct = 60

            report = analyze_codebase_directory(extract_dir)
            scan = CodebaseScan(
                project_id=project_id,
                source_label=sanitize_filename(filename),
                scan_mode="zip",
                total_files=report["total_files"],
                total_loc=report["total_loc"],
                languages_json=report["languages"],
                report_json=report,
                created_by=user_id,
            )
            self.session.add(scan)
            job.status = "completed"
            job.progress_pct = 100
            job.finished_at = utcnow()
            job.result_json = {"total_files": report["total_files"], "total_loc": report["total_loc"]}
            await self.audit.log(
                "codebase.scanned.zip",
                "project",
                project_id,
                actor_user_id=user_id,
                details={"files": report["total_files"], "loc": report["total_loc"]},
            )
            await self.session.commit()
            return scan
        except Exception as exc:
            job.status = "failed"
            job.error_message = str(exc)[:1000]
            job.finished_at = utcnow()
            await self.session.commit()
            raise
        finally:
            shutil.rmtree(tmp_root, ignore_errors=True)

    async def scan_github_codebase(
        self, project_id: str, user_id: str, repo: str, ref: str | None = None
    ) -> CodebaseScan:
        target = parse_repo_ref(repo, ref)
        raw = await download_repo_zip(target, self.settings.max_upload_zip_bytes)
        scan = await self.scan_zip_codebase(project_id, user_id, target.zip_name, raw)
        scan.scan_mode = "github"
        scan.source_label = target.label
        await self.audit.log(
            "codebase.scanned.github", "project", project_id, actor_user_id=user_id, details={"repo": target.label}
        )
        await self.session.commit()
        return scan

    async def scan_local_codebase(self, project_id: str, user_id: str, local_path: str) -> CodebaseScan:
        target = Path(local_path).resolve()
        if not target.exists() or not target.is_dir():
            raise ValidationDomainError("Provided local directory path does not exist.", code="INVALID_LOCAL_PATH")
        report = analyze_codebase_directory(target)
        scan = CodebaseScan(
            project_id=project_id,
            source_label=str(target),
            scan_mode="local",
            total_files=report["total_files"],
            total_loc=report["total_loc"],
            languages_json=report["languages"],
            report_json=report,
            created_by=user_id,
        )
        self.session.add(scan)
        await self.audit.log("codebase.scanned.local", "project", project_id, actor_user_id=user_id)
        await self.session.commit()
        return scan

    async def create_diagram_from_payload(self, project_id: str, user_id: str, payload: dict[str, Any]) -> ArchitectureDiagram:
        diag = ArchitectureDiagram(
            project_id=project_id,
            name=sanitize_text(payload["name"], 160),
            diagram_type=payload.get("diagram_type", "component"),
            description=sanitize_text(payload.get("description", ""), 2000),
            created_by=user_id,
        )
        self.session.add(diag)
        await self.session.flush()

        id_map: dict[str, str] = {}
        for comp in payload.get("components", []):
            old_id = str(comp.get("id") or uuid.uuid4())
            new_id = str(uuid.uuid4())
            id_map[old_id] = new_id
            self.session.add(
                ArchitectureComponent(
                    id=new_id,
                    diagram_id=diag.id,
                    component_type=comp["component_type"],
                    name=sanitize_text(comp["name"], 160),
                    layer=comp.get("layer", "application"),
                    x=float(comp.get("x", 100.0)),
                    y=float(comp.get("y", 100.0)),
                    width=float(comp.get("width", 200.0)),
                    height=float(comp.get("height", 96.0)),
                    properties_json=comp.get("properties_json", {}),
                    metadata_json=comp.get("metadata_json", {}),
                )
            )
        await self.session.flush()

        for conn in payload.get("connections", []):
            s_id = id_map.get(str(conn["source_component_id"]))
            t_id = id_map.get(str(conn["target_component_id"]))
            if s_id and t_id:
                self.session.add(
                    ArchitectureConnection(
                        diagram_id=diag.id,
                        source_component_id=s_id,
                        target_component_id=t_id,
                        label=sanitize_text(conn.get("label", ""), 160),
                        protocol=conn.get("protocol", "HTTPS"),
                        direction=conn.get("direction", "unidirectional"),
                        relationship_type=conn.get("relationship_type", "calls"),
                        properties_json=conn.get("properties_json", {}),
                    )
                )
        await self.session.commit()
        loaded = await self.arch_repo.get_diagram_full(diag.id)
        assert loaded is not None
        return loaded

    async def create_from_template(self, project_id: str, user_id: str, template_id: str, name: str | None) -> ArchitectureDiagram:
        payload = instantiate_template(template_id)
        if not payload:
            raise NotFoundError("Diagram template")
        if name:
            payload["name"] = name
        return await self.create_diagram_from_payload(project_id, user_id, payload)

    async def generate_diagram(self, project_id: str, user_id: str, spec: dict[str, Any]) -> ArchitectureDiagram:
        payload = generate_structured_diagram(spec)
        return await self.create_diagram_from_payload(project_id, user_id, payload)

    async def scan_to_diagram(self, scan_id: str, user_id: str, name: str | None) -> ArchitectureDiagram:
        scan = await self.analysis_repo.get_codebase_scan(scan_id)
        if not scan:
            raise NotFoundError("Codebase scan")
        payload = codebase_report_to_diagram(scan.report_json, name or f"Codebase: {scan.source_label}")
        return await self.create_diagram_from_payload(scan.project_id, user_id, payload)

    async def apply_auto_layout(self, diagram_id: str) -> ArchitectureDiagram:
        diag = await self.arch_repo.get_diagram_full(diagram_id)
        if not diag:
            raise NotFoundError("Architecture diagram")
        comps, conns = self._serialize_diagram_elements(diag)
        laid = auto_layout_components(comps, conns)
        pos_by_id = {c["id"]: (c["x"], c["y"]) for c in laid}
        for comp in diag.components:
            if comp.id in pos_by_id:
                comp.x, comp.y = pos_by_id[comp.id]
        await self.session.commit()
        loaded = await self.arch_repo.get_diagram_full(diagram_id)
        assert loaded is not None
        return loaded

    async def generate_document(
        self,
        project_id: str,
        user_id: str,
        doc_type: str,
        fmt: str,
        title_override: str | None,
        diagram_id: str | None,
    ) -> DocumentationRecord:
        proj = await self.workspace_repo.get_project(project_id)
        if not proj:
            raise NotFoundError("Project")

        diags_raw = (
            [await self.arch_repo.get_diagram_full(diagram_id)]
            if diagram_id
            else [await self.arch_repo.get_diagram_full(d.id) for d in await self.arch_repo.list_diagrams(project_id)]
        )
        diags_data = []
        for d in diags_raw:
            if not d:
                continue
            id_to_name = {c.id: c.name for c in d.components}
            diags_data.append(
                {
                    "id": d.id,
                    "name": d.name,
                    "diagram_type": d.diagram_type,
                    "description": d.description,
                    "components": [
                        {
                            "name": c.name,
                            "component_type": c.component_type,
                            "layer": c.layer,
                            "properties_json": c.properties_json,
                        }
                        for c in d.components
                    ],
                    "connections": [
                        {
                            "source_name": id_to_name.get(e.source_component_id, e.source_component_id),
                            "target_name": id_to_name.get(e.target_component_id, e.target_component_id),
                            "protocol": e.protocol,
                            "relationship_type": e.relationship_type,
                            "label": e.label,
                        }
                        for e in d.connections
                    ],
                }
            )

        analyses = await self.analysis_repo.list_project_analyses(project_id)
        latest_analysis = None
        if analyses:
            a = analyses[0]
            latest_analysis = {
                "health_score": a.health_score,
                "risk_level": a.risk_level,
                "issues": [
                    {
                        "severity": i.severity,
                        "rule_code": i.rule_code,
                        "title": i.title,
                        "description": i.description,
                    }
                    for i in a.issues
                ],
            }

        recs = await self.analysis_repo.list_recommendations(project_id)
        rec_dicts = [
            {
                "pattern_name": r.pattern_name,
                "fit_score": r.fit_score,
                "reasons": r.reasons_json,
                "advantages": r.advantages_json,
                "tradeoffs": r.tradeoffs_json,
            }
            for r in recs
        ]

        title, md_text = generate_documentation_content(
            doc_type=doc_type,
            project={
                "name": proj.name,
                "slug": proj.slug,
                "description": proj.description,
                "architecture_pattern": proj.architecture_pattern,
            },
            diagrams=diags_data,
            latest_analysis=latest_analysis,
            recommendations=rec_dicts,
            title_override=title_override,
        )

        content_text = md_text
        file_path: str | None = None
        if fmt == "json":
            content_text = json.dumps(
                {
                    "title": title,
                    "doc_type": doc_type,
                    "project": proj.name,
                    "diagrams": diags_data,
                    "latest_analysis": latest_analysis,
                    "recommendations": rec_dicts[:5],
                    "markdown_preview": md_text,
                },
                indent=2,
            )
        elif fmt == "pdf":
            pdf_dir = self.settings.storage_path / "docs" / project_id
            pdf_path = pdf_dir / f"{uuid.uuid4()}_{doc_type}.pdf"
            render_pdf_from_markdown(title, md_text, pdf_path)
            file_path = str(pdf_path)

        doc_rec = DocumentationRecord(
            project_id=project_id,
            doc_type=doc_type,
            title=title,
            format=fmt,
            content_text=content_text,
            file_path=file_path,
            created_by=user_id,
        )
        self.session.add(doc_rec)
        await self.audit.log("documentation.generated", "project", project_id, actor_user_id=user_id, details={"doc_type": doc_type, "format": fmt})
        await self.session.commit()
        return doc_rec
