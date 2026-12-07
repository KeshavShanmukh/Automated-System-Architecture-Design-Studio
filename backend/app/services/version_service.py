"""Architecture version control service: snapshots, structural diffing, and restoration."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.models.architecture import (
    ArchitectureComponent,
    ArchitectureConnection,
    ArchitectureDiagram,
    ArchitectureVersion,
)
from app.repositories.architecture_repo import ArchitectureRepository
from app.security.sanitizer import sanitize_text
from app.services.audit_service import AuditService


class VersionService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.arch_repo = ArchitectureRepository(session)
        self.audit = AuditService(session)

    async def create_snapshot(
        self,
        project_id: str,
        user_id: str,
        change_summary: str,
        tag: str = "",
        diagram_id: str | None = None,
    ) -> ArchitectureVersion:
        diagrams = (
            [await self.arch_repo.get_diagram_full(diagram_id)]
            if diagram_id
            else [await self.arch_repo.get_diagram_full(d.id) for d in await self.arch_repo.list_diagrams(project_id)]
        )
        serialized_diagrams = []
        for d in diagrams:
            if not d:
                continue
            serialized_diagrams.append(
                {
                    "id": d.id,
                    "name": d.name,
                    "diagram_type": d.diagram_type,
                    "description": d.description,
                    "layers_json": d.layers_json,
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
            )

        version_num = await self.arch_repo.next_version_number(project_id)
        ver = ArchitectureVersion(
            project_id=project_id,
            diagram_id=diagram_id,
            version_number=version_num,
            tag=sanitize_text(tag, 64),
            change_summary=sanitize_text(change_summary, 1000),
            snapshot_json={"diagrams": serialized_diagrams},
            created_by=user_id,
        )
        self.session.add(ver)
        await self.audit.log(
            "version.created",
            "project",
            project_id,
            actor_user_id=user_id,
            details={"version_number": version_num, "tag": ver.tag},
        )
        await self.session.commit()
        return ver

    async def compare_versions(self, version_a_id: str, version_b_id: str) -> dict:
        va = await self.arch_repo.get_version(version_a_id)
        vb = await self.arch_repo.get_version(version_b_id)
        if not va or not vb:
            raise NotFoundError("Architecture version")
        if va.project_id != vb.project_id:
            raise ValidationDomainError("Cannot compare versions across different projects.")

        def extract_names(snap: dict) -> tuple[set[str], set[tuple[str, str, str]]]:
            comps: set[str] = set()
            conns: set[tuple[str, str, str]] = set()
            for d in snap.get("diagrams", []):
                id_to_name = {c["id"]: c["name"] for c in d.get("components", [])}
                for c in d.get("components", []):
                    comps.add(f"{d['name']}::{c['name']} ({c['component_type']})")
                for e in d.get("connections", []):
                    src = id_to_name.get(e["source_component_id"], e["source_component_id"])
                    tgt = id_to_name.get(e["target_component_id"], e["target_component_id"])
                    conns.add((src, tgt, e.get("label", "")))
            return comps, conns

        comps_a, conns_a = extract_names(va.snapshot_json)
        comps_b, conns_b = extract_names(vb.snapshot_json)

        return {
            "version_a": {"id": va.id, "version_number": va.version_number, "tag": va.tag},
            "version_b": {"id": vb.id, "version_number": vb.version_number, "tag": vb.tag},
            "added_components": sorted(comps_b - comps_a),
            "removed_components": sorted(comps_a - comps_b),
            "added_connections": [f"{s} -> {t} [{l}]" for s, t, l in sorted(conns_b - conns_a)],
            "removed_connections": [f"{s} -> {t} [{l}]" for s, t, l in sorted(conns_a - conns_b)],
        }

    async def restore_version(self, version_id: str, user_id: str) -> ArchitectureVersion:
        ver = await self.arch_repo.get_version(version_id)
        if not ver:
            raise NotFoundError("Architecture version")

        for diag_snap in ver.snapshot_json.get("diagrams", []):
            diag = await self.arch_repo.get_diagram_full(diag_snap["id"])
            if not diag:
                diag = ArchitectureDiagram(
                    id=diag_snap["id"],
                    project_id=ver.project_id,
                    name=diag_snap["name"],
                    diagram_type=diag_snap.get("diagram_type", "component"),
                    description=diag_snap.get("description", ""),
                    layers_json=diag_snap.get("layers_json", []),
                    created_by=user_id,
                )
                self.session.add(diag)
                await self.session.flush()
            comps = [
                ArchitectureComponent(
                    id=c["id"],
                    diagram_id=diag.id,
                    parent_group_id=c.get("parent_group_id"),
                    component_type=c["component_type"],
                    name=c["name"],
                    layer=c.get("layer", "application"),
                    x=c.get("x", 100.0),
                    y=c.get("y", 100.0),
                    width=c.get("width", 200.0),
                    height=c.get("height", 96.0),
                    properties_json=c.get("properties_json", {}),
                    metadata_json=c.get("metadata_json", {}),
                )
                for c in diag_snap.get("components", [])
            ]
            conns = [
                ArchitectureConnection(
                    id=e["id"],
                    diagram_id=diag.id,
                    source_component_id=e["source_component_id"],
                    target_component_id=e["target_component_id"],
                    label=e.get("label", ""),
                    protocol=e.get("protocol", "HTTPS"),
                    direction=e.get("direction", "unidirectional"),
                    relationship_type=e.get("relationship_type", "calls"),
                    properties_json=e.get("properties_json", {}),
                )
                for e in diag_snap.get("connections", [])
            ]
            await self.arch_repo.replace_diagram_elements(diag.id, comps, conns)

        await self.audit.log(
            "version.restored",
            "project",
            ver.project_id,
            actor_user_id=user_id,
            details={"restored_version": ver.version_number},
        )
        await self.session.commit()
        return ver
