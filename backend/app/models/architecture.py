"""Architecture diagrams, components, connections, and version snapshots ORM models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class ArchitectureDiagram(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "architecture_diagrams"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    diagram_type: Mapped[str] = mapped_column(String(48), default="component", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    viewport_json: Mapped[dict] = mapped_column(JSON, default=lambda: {"x": 0, "y": 0, "zoom": 1}, nullable=False)
    layers_json: Mapped[list] = mapped_column(
        JSON,
        default=lambda: [
            {"id": "presentation", "name": "Presentation", "visible": True},
            {"id": "edge", "name": "Edge & Security", "visible": True},
            {"id": "application", "name": "Application", "visible": True},
            {"id": "messaging", "name": "Messaging & Async", "visible": True},
            {"id": "data", "name": "Data & Storage", "visible": True},
            {"id": "external", "name": "External & Infra", "visible": True},
        ],
        nullable=False,
    )
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    components: Mapped[list[ArchitectureComponent]] = relationship(
        back_populates="diagram", cascade="all, delete-orphan"
    )
    connections: Mapped[list[ArchitectureConnection]] = relationship(
        back_populates="diagram", cascade="all, delete-orphan"
    )


class ArchitectureComponent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "architecture_components"

    diagram_id: Mapped[str] = mapped_column(
        ForeignKey("architecture_diagrams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_group_id: Mapped[str | None] = mapped_column(
        ForeignKey("architecture_components.id", ondelete="SET NULL"), nullable=True
    )
    component_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    layer: Mapped[str] = mapped_column(String(64), default="application", nullable=False)
    x: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    y: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    width: Mapped[float] = mapped_column(Float, default=200.0, nullable=False)
    height: Mapped[float] = mapped_column(Float, default=96.0, nullable=False)
    properties_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    diagram: Mapped[ArchitectureDiagram] = relationship(back_populates="components")


class ArchitectureConnection(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "architecture_connections"

    diagram_id: Mapped[str] = mapped_column(
        ForeignKey("architecture_diagrams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_component_id: Mapped[str] = mapped_column(
        ForeignKey("architecture_components.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_component_id: Mapped[str] = mapped_column(
        ForeignKey("architecture_components.id", ondelete="CASCADE"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    protocol: Mapped[str] = mapped_column(String(64), default="HTTPS", nullable=False)
    direction: Mapped[str] = mapped_column(String(32), default="unidirectional", nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(64), default="calls", nullable=False)
    properties_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    diagram: Mapped[ArchitectureDiagram] = relationship(back_populates="connections")


class ArchitectureVersion(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "architecture_versions"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    diagram_id: Mapped[str | None] = mapped_column(
        ForeignKey("architecture_diagrams.id", ondelete="SET NULL"), nullable=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    tag: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    change_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    snapshot_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
