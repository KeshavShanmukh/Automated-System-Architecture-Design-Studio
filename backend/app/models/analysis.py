"""Analysis results, issues, recommendations, dependencies, codebase scans, and documentation models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin, utcnow


class AnalysisResult(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "analysis_results"
    __table_args__ = (CheckConstraint("health_score >= 0 AND health_score <= 100", name="ck_health_score_range"),)

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    diagram_id: Mapped[str | None] = mapped_column(
        ForeignKey("architecture_diagrams.id", ondelete="SET NULL"), nullable=True, index=True
    )
    version_id: Mapped[str | None] = mapped_column(
        ForeignKey("architecture_versions.id", ondelete="SET NULL"), nullable=True
    )
    source_type: Mapped[str] = mapped_column(String(32), default="diagram", nullable=False)
    health_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    issues: Mapped[list[ArchitectureIssue]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )


class ArchitectureIssue(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "architecture_issues"

    analysis_id: Mapped[str] = mapped_column(
        ForeignKey("analysis_results.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    affected_components_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    remediation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)

    analysis: Mapped[AnalysisResult] = relationship(back_populates="issues")


class Recommendation(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "recommendations"
    __table_args__ = (CheckConstraint("fit_score >= 0 AND fit_score <= 100", name="ck_fit_score_range"),)

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    pattern_name: Mapped[str] = mapped_column(String(120), nullable=False)
    fit_score: Mapped[float] = mapped_column(Float, nullable=False)
    requirements_snapshot_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    reasons_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    advantages_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    disadvantages_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    tradeoffs_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DependencyRecord(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "dependencies"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    diagram_id: Mapped[str | None] = mapped_column(
        ForeignKey("architecture_diagrams.id", ondelete="CASCADE"), nullable=True, index=True
    )
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    target_name: Mapped[str] = mapped_column(String(200), nullable=False)
    dependency_type: Mapped[str] = mapped_column(String(64), default="runtime", nullable=False)
    weight: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    depth: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_circular: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class DocumentationRecord(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "documentation"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    format: Mapped[str] = mapped_column(String(24), default="markdown", nullable=False)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    version_ref: Mapped[str] = mapped_column(String(64), default="1.0.0", nullable=False)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CodebaseScan(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "codebase_scans"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    source_label: Mapped[str] = mapped_column(String(255), nullable=False)
    scan_mode: Mapped[str] = mapped_column(String(32), nullable=False)  # zip | local
    total_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_loc: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    languages_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    report_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
