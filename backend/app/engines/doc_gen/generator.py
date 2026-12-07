"""Automated Technical Documentation Generator supporting Markdown, JSON, and PDF exports."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

DOC_TYPE_TITLES = {
    "srs": "Software Requirements Specification (SRS)",
    "sdd": "System Design Document (SDD)",
    "hld": "High-Level Design (HLD)",
    "lld": "Low-Level Design (LLD)",
    "adr": "Architecture Decision Records (ADR)",
    "component": "Component Specification Catalog",
    "database": "Database Architecture & Schema Documentation",
    "api": "API & Integration Specification",
    "deployment": "Deployment & Topology Documentation",
    "security": "Security & Threat Boundary Documentation",
}


def generate_documentation_content(
    doc_type: str,
    project: dict[str, Any],
    diagrams: list[dict[str, Any]],
    latest_analysis: dict[str, Any] | None,
    recommendations: list[dict[str, Any]],
    title_override: str | None = None,
) -> tuple[str, str]:
    title = title_override or f"{project['name']} - {DOC_TYPE_TITLES.get(doc_type, doc_type.upper())}"
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

    lines: list[str] = [
        f"# {title}",
        "",
        f"- **Project:** {project['name']} (`{project['slug']}`)",
        f"- **Pattern:** {project.get('architecture_pattern', 'unspecified')}",
        f"- **Generated At:** {now}",
        f"- **Document Type:** {DOC_TYPE_TITLES.get(doc_type, doc_type)}",
        "",
        "## 1. System Overview",
        project.get("description") or "No project description provided.",
        "",
    ]

    if doc_type in {"srs", "sdd", "hld", "component", "deployment"}:
        lines.append("## 2. Architecture Diagrams & Component Inventory")
        if not diagrams:
            lines.append("No architecture diagrams currently modeled in this workspace.")
        for diag in diagrams:
            lines.append(f"### Diagram: {diag['name']} ({diag['diagram_type']})")
            lines.append(diag.get("description") or "")
            lines.append("")
            lines.append("| Component | Type | Layer | Replicas |")
            lines.append("| :--- | :--- | :--- | :--- |")
            for comp in diag.get("components", []):
                reps = (comp.get("properties_json") or {}).get("replicas", 1)
                lines.append(f"| {comp['name']} | `{comp['component_type']}` | `{comp['layer']}` | {reps} |")
            lines.append("")
            lines.append("#### Component Connections")
            for conn in diag.get("connections", []):
                lines.append(
                    f"- `{conn['source_name']}` -> `{conn['target_name']}` ({conn['protocol']}: {conn['label'] or conn['relationship_type']})"
                )
            lines.append("")

    if doc_type in {"database", "lld", "sdd"}:
        lines.append("## 3. Data & Persistence Architecture")
        dbs = [
            c
            for d in diagrams
            for c in d.get("components", [])
            if c["component_type"] in {"database", "cache", "storage"}
        ]
        if not dbs:
            lines.append("No explicit database or storage nodes modeled yet.")
        else:
            for db in dbs:
                lines.append(f"- **{db['name']}** (`{db['component_type']}` in layer `{db['layer']}`) — Properties: `{json.dumps(db.get('properties_json', {}))}`")
        lines.append("")

    if doc_type in {"api", "lld", "sdd"}:
        lines.append("## 4. Service Interfaces & Protocols")
        apis = [
            conn
            for d in diagrams
            for conn in d.get("connections", [])
        ]
        if not apis:
            lines.append("No service contracts defined yet.")
        else:
            for conn in apis:
                lines.append(f"- **{conn['source_name']} -> {conn['target_name']}**: Protocol `{conn['protocol']}`, Relationship `{conn['relationship_type']}`, Contract `{conn['label'] or 'N/A'}`")
        lines.append("")

    if doc_type in {"security", "hld", "sdd"}:
        lines.append("## 5. Security Boundaries & Risk Findings")
        sec_nodes = [
            c
            for d in diagrams
            for c in d.get("components", [])
            if c["component_type"] in {"auth_service", "api_gateway", "load_balancer"}
        ]
        lines.append(f"- **Security/Edge Components Modeled:** {len(sec_nodes)}")
        if latest_analysis:
            lines.append(f"- **Latest Architecture Health Score:** {latest_analysis['health_score']}/100 ({latest_analysis['risk_level']} risk)")
            for issue in latest_analysis.get("issues", []):
                lines.append(f"  - [{issue['severity'].upper()}] `{issue['rule_code']}` {issue['title']}: {issue['description']}")
        lines.append("")

    if doc_type in {"adr", "srs", "hld"}:
        lines.append("## 6. Architecture Decision Records & Pattern Recommendations")
        if not recommendations:
            lines.append("No pattern evaluation records stored yet.")
        else:
            for idx, rec in enumerate(recommendations[:5], start=1):
                lines.append(f"### ADR-{idx:03d}: Evaluate {rec['pattern_name']} (Fit Score: {rec['fit_score']}/100)")
                lines.append("- **Context & Rationale:** " + "; ".join(rec.get("reasons", [])))
                lines.append("- **Advantages:** " + "; ".join(rec.get("advantages", [])))
                lines.append("- **Trade-offs:** " + "; ".join(rec.get("tradeoffs", [])))
                lines.append("")

    return title, "\n".join(lines)


def render_pdf_from_markdown(title: str, markdown_text: str, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=LETTER)
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Spacer(1, 12)]

    for raw_line in markdown_text.splitlines():
        line = raw_line.strip()
        if not line:
            story.append(Spacer(1, 6))
            continue
        safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if line.startswith("# "):
            story.append(Paragraph(safe[2:], styles["Heading1"]))
        elif line.startswith("## "):
            story.append(Paragraph(safe[3:], styles["Heading2"]))
        elif line.startswith("### "):
            story.append(Paragraph(safe[4:], styles["Heading3"]))
        else:
            story.append(Paragraph(safe, styles["BodyText"]))

    doc.build(story)
    return output_path
