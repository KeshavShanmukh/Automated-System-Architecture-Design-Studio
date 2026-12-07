"""Architecture studio, analysis, recommendation, codebase, docs, and versioning schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ComponentDTO(BaseModel):
    id: str | None = None
    parent_group_id: str | None = None
    component_type: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    layer: str = Field(default="application", max_length=64)
    x: float = 100.0
    y: float = 100.0
    width: float = 200.0
    height: float = 96.0
    properties_json: dict[str, Any] = Field(default_factory=dict)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class ConnectionDTO(BaseModel):
    id: str | None = None
    source_component_id: str
    target_component_id: str
    label: str = Field(default="", max_length=160)
    protocol: str = Field(default="HTTPS", max_length=64)
    direction: str = Field(default="unidirectional", pattern=r"^(unidirectional|bidirectional)$")
    relationship_type: str = Field(default="calls", max_length=64)
    properties_json: dict[str, Any] = Field(default_factory=dict)


class DiagramCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    diagram_type: str = Field(default="component", max_length=48)
    description: str = Field(default="", max_length=2000)


class DiagramCanvasUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = None
    viewport_json: dict[str, Any] | None = None
    layers_json: list[dict[str, Any]] | None = None
    components: list[ComponentDTO]
    connections: list[ConnectionDTO]


class DiagramFromTemplateRequest(BaseModel):
    template_id: str
    name: str | None = None


class DiagramGenerateRequest(BaseModel):
    diagram_type: str = Field(
        pattern=r"^(context|container|component|deployment|erd|sequence|dfd|uml)$"
    )
    name: str = Field(min_length=2, max_length=160)
    system_name: str = Field(min_length=2, max_length=120)
    actors: list[str] = Field(default_factory=list)
    services: list[str] = Field(default_factory=list)
    datastores: list[str] = Field(default_factory=list)
    external_systems: list[str] = Field(default_factory=list)
    use_messaging: bool = True
    use_cache: bool = True
    use_api_gateway: bool = True


class RecommendationInput(BaseModel):
    project_id: str
    team_size: int = Field(default=8, ge=1, le=5000)
    expected_rps: int = Field(default=500, ge=1, le=10_000_000)
    domain_complexity: str = Field(default="medium", pattern=r"^(low|medium|high|very_high)$")
    deployment_frequency: str = Field(default="weekly", pattern=r"^(monthly|weekly|daily|continuous)$")
    consistency_requirement: str = Field(default="strong", pattern=r"^(eventual|strong|mixed)$")
    compliance_strictness: str = Field(default="medium", pattern=r"^(low|medium|high)$")
    independent_scaling_needed: bool = False
    event_driven_workflows: bool = False
    read_write_asymmetry: bool = False
    offline_or_desktop_client: bool = False
    budget_constraint: str = Field(default="moderate", pattern=r"^(tight|moderate|flexible)$")


class DocumentationGenerateRequest(BaseModel):
    doc_type: str = Field(
        pattern=r"^(srs|sdd|hld|lld|adr|component|database|api|deployment|security)$"
    )
    title: str | None = Field(default=None, max_length=200)
    diagram_id: str | None = None
    format: str = Field(default="markdown", pattern=r"^(markdown|json|pdf)$")


class VersionCreateRequest(BaseModel):
    diagram_id: str | None = None
    tag: str = Field(default="", max_length=64)
    change_summary: str = Field(min_length=2, max_length=1000)


class LocalCodebaseScanRequest(BaseModel):
    local_path: str = Field(min_length=1, max_length=500)


class IssueStatusUpdate(BaseModel):
    status: str = Field(pattern=r"^(open|acknowledged|resolved)$")


class AdminRoleAssignRequest(BaseModel):
    role_name: str


class GitHubScanRequest(BaseModel):
    repo: str = Field(min_length=3, max_length=200, description="'owner/repo' or a github.com URL")
    ref: str | None = Field(default=None, max_length=200, description="Branch, tag or commit; default branch if omitted")
