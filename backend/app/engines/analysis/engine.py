"""Rule-based Automated Architecture Analysis Engine (deterministic, zero fake findings)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.engines.dependency.analyzer import DependencyReport, analyze_dependencies


@dataclass
class DetectedIssue:
    rule_code: str
    category: str
    severity: str  # critical | high | medium | low | info
    title: str
    description: str
    affected_components: list[str]
    remediation: str


@dataclass
class ArchitectureAnalysisReport:
    health_score: float
    risk_level: str
    summary: str
    metrics: dict[str, Any]
    issues: list[DetectedIssue] = field(default_factory=list)


SEVERITY_PENALTY = {
    "critical": 18.0,
    "high": 11.0,
    "medium": 6.0,
    "low": 2.5,
    "info": 0.0,
}

FRONTEND_TYPES = {"frontend", "web_app", "mobile_app"}
BACKEND_TYPES = {"backend", "rest_service", "graphql_service", "microservice"}
DATA_TYPES = {"database", "storage"}
GATEWAY_TYPES = {"api_gateway", "load_balancer"}
AUTH_TYPES = {"auth_service"}
CACHE_TYPES = {"cache"}
QUEUE_TYPES = {"message_queue"}


def analyze_architecture(
    components: list[dict[str, Any]],
    connections: list[dict[str, Any]],
) -> ArchitectureAnalysisReport:
    dep_report: DependencyReport = analyze_dependencies(components, connections)
    issues: list[DetectedIssue] = []

    comp_map = {str(c["id"]): c for c in components}
    metrics_by_id = {m.component_id: m for m in dep_report.component_metrics}

    if not components:
        return ArchitectureAnalysisReport(
            health_score=0.0,
            risk_level="critical",
            summary="Diagram contains no components to analyze.",
            metrics={"node_count": 0, "edge_count": 0, "issue_count": 1},
            issues=[
                DetectedIssue(
                    rule_code="ARCH-EMPTY-001",
                    category="missing_layers",
                    severity="info",
                    title="Empty Architecture Diagram",
                    description="No architecture components have been placed in this diagram yet.",
                    affected_components=[],
                    remediation="Add core components (frontend, gateway, services, datastores) and connect them.",
                )
            ],
        )

    # 1. Circular dependencies
    for cycle in dep_report.cycles:
        issues.append(
            DetectedIssue(
                rule_code="ARCH-DEP-001",
                category="circular_dependency",
                severity="critical",
                title="Circular Dependency Cycle Detected",
                description=f"Components form a directed dependency cycle: {' -> '.join(cycle)} -> {cycle[0]}.",
                affected_components=cycle,
                remediation="Break the cycle using dependency inversion, shared domain events via a message queue, or extracting a shared core module.",
            )
        )

    # 2. Self-loops and duplicate connections (unnecessary dependencies)
    seen_pairs: dict[tuple[str, str], int] = {}
    for conn in connections:
        src = str(conn["source_component_id"])
        tgt = str(conn["target_component_id"])
        if src == tgt and src in comp_map:
            issues.append(
                DetectedIssue(
                    rule_code="ARCH-DEP-002",
                    category="unnecessary_dependency",
                    severity="medium",
                    title="Self-Referential Component Connection",
                    description=f"Component '{comp_map[src]['name']}' connects directly to itself.",
                    affected_components=[comp_map[src]["name"]],
                    remediation="Remove redundant self-edge or model internal sub-components explicitly.",
                )
            )
        seen_pairs[(src, tgt)] = seen_pairs.get((src, tgt), 0) + 1

    for (src, tgt), cnt in seen_pairs.items():
        if cnt > 1 and src in comp_map and tgt in comp_map:
            issues.append(
                DetectedIssue(
                    rule_code="ARCH-DEP-003",
                    category="unnecessary_dependency",
                    severity="low",
                    title="Duplicate Dependency Edge",
                    description=f"{cnt} parallel edges exist between '{comp_map[src]['name']}' and '{comp_map[tgt]['name']}'.",
                    affected_components=[comp_map[src]["name"], comp_map[tgt]["name"]],
                    remediation="Consolidate duplicate edges into a single clearly labeled contract.",
                )
            )

    # 3. Tight coupling & high complexity
    for m in dep_report.component_metrics:
        total_deg = m.fan_in + m.fan_out
        if total_deg >= 6:
            issues.append(
                DetectedIssue(
                    rule_code="ARCH-CPL-001",
                    category="tight_coupling",
                    severity="high" if total_deg >= 8 else "medium",
                    title=f"Tightly Coupled Hub Component: {m.name}",
                    description=f"'{m.name}' has {m.fan_in} incoming and {m.fan_out} outgoing dependencies (total {total_deg}).",
                    affected_components=[m.name],
                    remediation="Decompose responsibilities using bounded contexts, facade interfaces, or event-driven pub/sub.",
                )
            )
        if m.fan_out >= 5 and m.component_type in BACKEND_TYPES:
            issues.append(
                DetectedIssue(
                    rule_code="ARCH-CMP-001",
                    category="high_complexity",
                    severity="medium",
                    title=f"High Outgoing Orchestration Complexity: {m.name}",
                    description=f"Service '{m.name}' synchronously depends on {m.fan_out} downstream targets.",
                    affected_components=[m.name],
                    remediation="Introduce an orchestrator/saga or asynchronous message broker to reduce synchronous fan-out.",
                )
            )

    # 4. Single Points of Failure (SPOF)
    has_lb = any(c.get("component_type") == "load_balancer" for c in components)
    for m in dep_report.component_metrics:
        comp = comp_map[m.component_id]
        props = comp.get("properties_json") or {}
        replicas = int(props.get("replicas", 1) or 1)
        is_critical_role = m.component_type in (DATA_TYPES | AUTH_TYPES | GATEWAY_TYPES | BACKEND_TYPES)
        if is_critical_role and m.fan_in >= 2 and replicas <= 1 and not props.get("ha_enabled", False):
            issues.append(
                DetectedIssue(
                    rule_code="ARCH-SPOF-001",
                    category="single_point_of_failure",
                    severity="high" if m.component_type in (DATA_TYPES | AUTH_TYPES | GATEWAY_TYPES) else "medium",
                    title=f"Single Point of Failure: {m.name}",
                    description=f"'{m.name}' ({m.component_type}) serves {m.fan_in} dependents with single-instance configuration (replicas={replicas}).",
                    affected_components=[m.name],
                    remediation="Enable multi-replica deployment behind a load balancer or active-passive clustering/failover.",
                )
            )

    # 5. Separation of concerns & incorrect component relationships
    for conn in connections:
        src = comp_map.get(str(conn["source_component_id"]))
        tgt = comp_map.get(str(conn["target_component_id"]))
        if not src or not tgt:
            continue
        st = src.get("component_type", "")
        tt = tgt.get("component_type", "")
        if st in FRONTEND_TYPES and tt in DATA_TYPES:
            issues.append(
                DetectedIssue(
                    rule_code="ARCH-SOC-001",
                    category="poor_separation_of_concerns",
                    severity="critical",
                    title="Frontend Directly Accessing Datastore",
                    description=f"'{src['name']}' ({st}) connects directly to '{tgt['name']}' ({tt}), bypassing API and domain layers.",
                    affected_components=[src["name"], tgt["name"]],
                    remediation="Route client requests through an API Gateway and backend service layer enforcing auth and validation.",
                )
            )
        if st in DATA_TYPES and tt in (FRONTEND_TYPES | GATEWAY_TYPES | BACKEND_TYPES):
            issues.append(
                DetectedIssue(
                    rule_code="ARCH-REL-001",
                    category="incorrect_relationship",
                    severity="high",
                    title="Inverted Dependency from Datastore to Compute",
                    description=f"Datastore '{src['name']}' initiates a dependency toward '{tgt['name']}'.",
                    affected_components=[src["name"], tgt["name"]],
                    remediation="Invert dependency direction so services query/subscribe to the datastore or publish events via CDC.",
                )
            )

    # 6. Missing security boundaries
    frontends = [c for c in components if c.get("component_type") in FRONTEND_TYPES]
    backends = [c for c in components if c.get("component_type") in BACKEND_TYPES]
    gateways = [c for c in components if c.get("component_type") in GATEWAY_TYPES]
    auth_svcs = [c for c in components if c.get("component_type") in AUTH_TYPES]

    if frontends and backends and not gateways:
        issues.append(
            DetectedIssue(
                rule_code="ARCH-SEC-001",
                category="missing_security_boundary",
                severity="high",
                title="Missing API Gateway / Edge Security Boundary",
                description="Frontend applications communicate with backend services without an API Gateway or edge proxy.",
                affected_components=[c["name"] for c in frontends[:3]],
                remediation="Introduce an API Gateway for centralized rate limiting, TLS termination, and token verification.",
            )
        )
    if backends and not auth_svcs:
        issues.append(
            DetectedIssue(
                rule_code="ARCH-SEC-002",
                category="missing_security_boundary",
                severity="medium",
                title="No Dedicated Authentication / Identity Boundary",
                description="Backend services are modeled without an Authentication Service or identity provider component.",
                affected_components=[c["name"] for c in backends[:3]],
                remediation="Add an Auth Service (WebAuthn/TOTP/RBAC) to isolate credential verification from business services.",
            )
        )

    # 7. Database bottlenecks & anti-patterns (shared DB across microservices)
    for c in components:
        if c.get("component_type") == "database":
            m = metrics_by_id.get(str(c["id"]))
            if m and m.fan_in >= 3:
                incoming_svcs = [
                    comp_map[str(e["source_component_id"])]["name"]
                    for e in connections
                    if str(e["target_component_id"]) == str(c["id"]) and str(e["source_component_id"]) in comp_map
                ]
                issues.append(
                    DetectedIssue(
                        rule_code="ARCH-DB-001",
                        category="database_bottleneck",
                        severity="high",
                        title=f"Shared Database Contention Risk: {c['name']}",
                        description=f"Database '{c['name']}' is accessed directly by {m.fan_in} services ({', '.join(incoming_svcs[:5])}).",
                        affected_components=[c["name"], *incoming_svcs[:4]],
                        remediation="Apply database-per-service ownership or introduce read replicas, caching, and CQRS projections.",
                    )
                )

    # 8. Scalability limitations
    has_cache = any(c.get("component_type") in CACHE_TYPES for c in components)
    has_queue = any(c.get("component_type") in QUEUE_TYPES for c in components)
    if len(backends) >= 3 and not has_cache:
        issues.append(
            DetectedIssue(
                rule_code="ARCH-SCL-001",
                category="scalability_limitation",
                severity="medium",
                title="Missing Caching Layer for Multi-Service Workload",
                description="Multiple backend services operate without a distributed cache layer, increasing read load on datastores.",
                affected_components=[c["name"] for c in backends[:3]],
                remediation="Add an in-memory Cache (e.g., Redis) for hot reads, session lookup, and rate-limiting counters.",
            )
        )
    if len(backends) >= 3 and not has_lb:
        issues.append(
            DetectedIssue(
                rule_code="ARCH-SCL-002",
                category="scalability_limitation",
                severity="medium",
                title="Missing Load Balancer for Horizontal Scaling",
                description="Multiple services are defined without an explicit Load Balancer distributing traffic.",
                affected_components=[c["name"] for c in backends[:3]],
                remediation="Place a Load Balancer ahead of stateless service tiers to support horizontal autoscaling.",
            )
        )
    if dep_report.max_depth >= 5 and not has_queue:
        issues.append(
            DetectedIssue(
                rule_code="ARCH-ANTI-001",
                category="anti_pattern",
                severity="high",
                title="Deep Synchronous Call Chain (Distributed Monolith Risk)",
                description=f"Call chain reaches depth {dep_report.max_depth} without asynchronous message queues.",
                affected_components=[m.name for m in dep_report.component_metrics if m.depth >= 4][:5],
                remediation="Decouple long synchronous chains with an Event Bus / Message Queue and idempotent consumers.",
            )
        )

    # 9. Unused / orphan components
    for orphan in dep_report.unused_components:
        issues.append(
            DetectedIssue(
                rule_code="ARCH-DEP-004",
                category="unused_component",
                severity="low",
                title=f"Disconnected Component: {orphan['name']}",
                description=f"Component '{orphan['name']}' has zero incoming or outgoing connections.",
                affected_components=[orphan["name"]],
                remediation="Connect this component to its callers/dependencies or remove dead infrastructure.",
            )
        )

    # 10. Missing layers
    present_types = {c.get("component_type", "") for c in components}
    if not (present_types & DATA_TYPES) and len(components) >= 2:
        issues.append(
            DetectedIssue(
                rule_code="ARCH-LAY-001",
                category="missing_layers",
                severity="medium",
                title="Missing Persistence / Data Layer",
                description="Architecture defines compute/client nodes without any Database or Storage component.",
                affected_components=[],
                remediation="Model primary persistence (Database / Object Storage) to capture state boundaries.",
            )
        )

    # Health score & risk classification
    total_penalty = sum(SEVERITY_PENALTY.get(i.severity, 0.0) for i in issues)
    health_score = round(max(0.0, min(100.0, 100.0 - total_penalty)), 1)

    has_critical = any(i.severity == "critical" for i in issues)
    if has_critical or health_score < 45:
        risk_level = "critical"
    elif health_score < 68:
        risk_level = "high"
    elif health_score < 85:
        risk_level = "moderate"
    else:
        risk_level = "low"

    summary = (
        f"Evaluated {dep_report.node_count} components and {dep_report.edge_count} connections. "
        f"Found {len(issues)} architectural findings (health score {health_score}/100, risk: {risk_level})."
    )

    metrics = {
        "node_count": dep_report.node_count,
        "edge_count": dep_report.edge_count,
        "density": dep_report.density,
        "max_depth": dep_report.max_depth,
        "cycle_count": len(dep_report.cycles),
        "unused_count": len(dep_report.unused_components),
        "overall_coupling_index": dep_report.overall_coupling_index,
        "dependency_risk_score": dep_report.overall_risk_score,
        "issue_count": len(issues),
        "severity_counts": {
            sev: sum(1 for i in issues if i.severity == sev)
            for sev in ("critical", "high", "medium", "low", "info")
        },
    }

    return ArchitectureAnalysisReport(
        health_score=health_score,
        risk_level=risk_level,
        summary=summary,
        metrics=metrics,
        issues=issues,
    )


def compare_analysis_reports(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    before_codes = {i["rule_code"] + "::" + i["title"] for i in before.get("issues", [])}
    after_codes = {i["rule_code"] + "::" + i["title"] for i in after.get("issues", [])}
    return {
        "health_score_delta": round(after["health_score"] - before["health_score"], 2),
        "before_health_score": before["health_score"],
        "after_health_score": after["health_score"],
        "resolved_issues": sorted(before_codes - after_codes),
        "new_issues": sorted(after_codes - before_codes),
        "persistent_issues": sorted(before_codes & after_codes),
    }
