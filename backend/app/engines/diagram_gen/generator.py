"""Automated Architecture Diagram Generator, Templates, and Auto-Layout Solver."""

from __future__ import annotations

import uuid
from typing import Any

import networkx as nx

STARTER_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "scalable-microservices",
        "name": "Scalable Web & Microservices Reference",
        "diagram_type": "container",
        "description": "Layered web app with Load Balancer, API Gateway, Auth Service, Core Services, Cache, Queue, and isolated Databases.",
        "components": [
            {"key": "web", "type": "frontend", "name": "Web SPA Client", "layer": "presentation", "x": 60, "y": 140},
            {"key": "lb", "type": "load_balancer", "name": "Edge Load Balancer", "layer": "edge", "x": 320, "y": 140, "props": {"ha_enabled": True, "replicas": 2}},
            {"key": "gw", "type": "api_gateway", "name": "API Gateway", "layer": "edge", "x": 580, "y": 140, "props": {"ha_enabled": True, "replicas": 2}},
            {"key": "auth", "type": "auth_service", "name": "Identity & WebAuthn Service", "layer": "application", "x": 860, "y": 40, "props": {"replicas": 2}},
            {"key": "orders", "type": "microservice", "name": "Order Service", "layer": "application", "x": 860, "y": 160, "props": {"replicas": 2}},
            {"key": "billing", "type": "microservice", "name": "Billing Service", "layer": "application", "x": 860, "y": 280, "props": {"replicas": 2}},
            {"key": "cache", "type": "cache", "name": "Redis Distributed Cache", "layer": "data", "x": 1160, "y": 40, "props": {"replicas": 2}},
            {"key": "mq", "type": "message_queue", "name": "Event Bus (Broker)", "layer": "messaging", "x": 1160, "y": 160, "props": {"replicas": 3}},
            {"key": "db1", "type": "database", "name": "Orders PostgreSQL", "layer": "data", "x": 1160, "y": 280, "props": {"ha_enabled": True, "replicas": 2}},
        ],
        "connections": [
            ("web", "lb", "HTTPS", "routes traffic"),
            ("lb", "gw", "HTTPS", "forwards"),
            ("gw", "auth", "gRPC", "verifies session"),
            ("gw", "orders", "REST", "routes orders"),
            ("gw", "billing", "REST", "routes billing"),
            ("orders", "cache", "TCP", "reads/writes cache"),
            ("orders", "mq", "AMQP", "publishes OrderCreated"),
            ("mq", "billing", "AMQP", "consumes events"),
            ("orders", "db1", "SQL", "persists orders"),
        ],
    },
    {
        "id": "clean-modular-monolith",
        "name": "Clean Modular Monolith",
        "diagram_type": "component",
        "description": "Single-deployable modular backend with clear API gateway, auth, cache, and relational persistence.",
        "components": [
            {"key": "ui", "type": "frontend", "name": "React Frontend", "layer": "presentation", "x": 80, "y": 150},
            {"key": "gw", "type": "api_gateway", "name": "Reverse Proxy / WAF", "layer": "edge", "x": 340, "y": 150, "props": {"ha_enabled": True}},
            {"key": "core", "type": "backend", "name": "Modular Monolith Core", "layer": "application", "x": 620, "y": 150, "props": {"replicas": 2}},
            {"key": "auth", "type": "auth_service", "name": "Local Auth & Passkey Module", "layer": "application", "x": 620, "y": 20, "props": {"replicas": 2}},
            {"key": "cache", "type": "cache", "name": "In-Memory Cache", "layer": "data", "x": 920, "y": 60},
            {"key": "db", "type": "database", "name": "Primary PostgreSQL", "layer": "data", "x": 920, "y": 220, "props": {"ha_enabled": True}},
        ],
        "connections": [
            ("ui", "gw", "HTTPS", "API calls"),
            ("gw", "core", "HTTP/2", "dispatches"),
            ("core", "auth", "In-Process", "verifies RBAC"),
            ("core", "cache", "RESP", "caches queries"),
            ("core", "db", "SQL", "ACID transactions"),
        ],
    },
    {
        "id": "anti-pattern-demo",
        "name": "Legacy Tightly-Coupled Baseline (For Analysis Demo)",
        "diagram_type": "component",
        "description": "Demonstrates circular dependencies, direct frontend-to-DB coupling, and missing security boundaries.",
        "components": [
            {"key": "fe", "type": "frontend", "name": "Legacy Web UI", "layer": "presentation", "x": 80, "y": 140},
            {"key": "svcA", "type": "backend", "name": "Monolith Service A", "layer": "application", "x": 380, "y": 60},
            {"key": "svcB", "type": "backend", "name": "Service B", "layer": "application", "x": 380, "y": 240},
            {"key": "db", "type": "database", "name": "Shared Legacy DB", "layer": "data", "x": 700, "y": 140},
        ],
        "connections": [
            ("fe", "db", "SQL", "direct query bypass"),
            ("fe", "svcA", "HTTP", "calls"),
            ("svcA", "svcB", "HTTP", "depends on"),
            ("svcB", "svcA", "HTTP", "cyclic callback"),
            ("svcA", "db", "SQL", "writes"),
            ("svcB", "db", "SQL", "writes"),
        ],
    },
]


def instantiate_template(template_id: str) -> dict[str, Any] | None:
    tpl = next((t for t in STARTER_TEMPLATES if t["id"] == template_id), None)
    if not tpl:
        return None
    key_to_id: dict[str, str] = {}
    components = []
    for c in tpl["components"]:
        cid = str(uuid.uuid4())
        key_to_id[c["key"]] = cid
        components.append(
            {
                "id": cid,
                "component_type": c["type"],
                "name": c["name"],
                "layer": c["layer"],
                "x": float(c["x"]),
                "y": float(c["y"]),
                "width": 200.0,
                "height": 96.0,
                "properties_json": c.get("props", {}),
                "metadata_json": {},
            }
        )
    connections = []
    for src_k, tgt_k, proto, label in tpl["connections"]:
        connections.append(
            {
                "id": str(uuid.uuid4()),
                "source_component_id": key_to_id[src_k],
                "target_component_id": key_to_id[tgt_k],
                "protocol": proto,
                "label": label,
                "direction": "unidirectional",
                "relationship_type": "calls",
                "properties_json": {},
            }
        )
    return {
        "name": tpl["name"],
        "diagram_type": tpl["diagram_type"],
        "description": tpl["description"],
        "components": components,
        "connections": connections,
    }


def auto_layout_components(components: list[dict[str, Any]], connections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compute layered topological X/Y coordinates using NetworkX."""
    if not components:
        return []
    g = nx.DiGraph()
    by_id = {str(c["id"]): dict(c) for c in components}
    for cid in by_id:
        g.add_node(cid)
    for e in connections:
        u, v = str(e["source_component_id"]), str(e["target_component_id"])
        if u in by_id and v in by_id and u != v:
            g.add_edge(u, v)

    layer_priority = {
        "presentation": 0,
        "edge": 1,
        "application": 2,
        "messaging": 3,
        "data": 4,
        "external": 5,
    }
    buckets: dict[int, list[str]] = {}
    for cid, comp in by_id.items():
        rank = layer_priority.get(comp.get("layer", "application"), 2)
        buckets.setdefault(rank, []).append(cid)

    laid_out: list[dict[str, Any]] = []
    for col_idx, rank in enumerate(sorted(buckets)):
        col_nodes = sorted(buckets[rank], key=lambda x: by_id[x]["name"])
        for row_idx, cid in enumerate(col_nodes):
            item = by_id[cid]
            item["x"] = float(80 + col_idx * 290)
            item["y"] = float(80 + row_idx * 150)
            laid_out.append(item)
    return laid_out


def generate_structured_diagram(spec: dict[str, Any]) -> dict[str, Any]:
    """Generate any of the 8 supported architecture diagram types from structured project specs."""
    dtype = spec["diagram_type"]
    sys_name = spec["system_name"]
    actors = spec.get("actors") or ["End User", "Administrator"]
    services = spec.get("services") or ["Core Service", "Auth Service"]
    datastores = spec.get("datastores") or ["Primary Database"]
    externals = spec.get("external_systems") or ["Internal Directory"]

    components: list[dict[str, Any]] = []
    connections: list[dict[str, Any]] = []

    def add_node(ctype: str, name: str, layer: str, x: float, y: float, props: dict | None = None) -> str:
        nid = str(uuid.uuid4())
        components.append(
            {
                "id": nid,
                "component_type": ctype,
                "name": name,
                "layer": layer,
                "x": x,
                "y": y,
                "width": 200.0,
                "height": 96.0,
                "properties_json": props or {},
                "metadata_json": {"generated_diagram_type": dtype},
            }
        )
        return nid

    def add_edge(src: str, tgt: str, label: str, protocol: str = "HTTPS", rel: str = "calls") -> None:
        connections.append(
            {
                "id": str(uuid.uuid4()),
                "source_component_id": src,
                "target_component_id": tgt,
                "label": label,
                "protocol": protocol,
                "direction": "unidirectional",
                "relationship_type": rel,
                "properties_json": {},
            }
        )

    if dtype == "context":
        actor_ids = [add_node("frontend", a, "presentation", 80, 80 + i * 140) for i, a in enumerate(actors)]
        sys_id = add_node("microservice", sys_name, "application", 420, 140, {"replicas": 2})
        ext_ids = [add_node("external_integration", ex, "external", 760, 80 + i * 140) for i, ex in enumerate(externals)]
        for aid in actor_ids:
            add_edge(aid, sys_id, "uses")
        for eid in ext_ids:
            add_edge(sys_id, eid, "integrates")

    elif dtype == "erd":
        for idx, ds in enumerate(datastores):
            ds_id = add_node("database", f"{ds} (Entity Table)", "data", 120 + idx * 320, 140, {"columns": ["id PK", "created_at"]})
            if idx > 0:
                add_edge(components[idx - 1]["id"], ds_id, "1:N foreign key", "SQL", "references")
        for s_idx, svc in enumerate(services):
            s_id = add_node("database", f"{svc}Entity", "data", 120 + s_idx * 300, 320, {"columns": ["id PK", "status"]})
            if datastores:
                add_edge(s_id, components[0]["id"], "belongs to", "SQL", "references")

    elif dtype == "deployment":
        lb = add_node("load_balancer", f"{sys_name} TLS LB", "edge", 80, 150, {"ha_enabled": True})
        gw = add_node("api_gateway", "Ingress / API Gateway", "edge", 360, 150, {"replicas": 2})
        add_edge(lb, gw, "TLS 1.3", "HTTPS")
        for i, svc in enumerate(services):
            pod = add_node("cloud_infra", f"Container Pod: {svc}", "application", 660, 60 + i * 140, {"replicas": 2})
            add_edge(gw, pod, "routes", "HTTP/2")
            if datastores:
                db_id = add_node("database", f"Managed {datastores[0]}", "data", 980, 150, {"ha_enabled": True}) if i == 0 else components[-1]["id"]
                add_edge(pod, db_id, "persists", "TCP/TLS")

    elif dtype in {"sequence", "dfd", "uml"}:
        prev = add_node("frontend", actors[0], "presentation", 80, 160)
        for i, svc in enumerate(services):
            cur = add_node("rest_service" if dtype != "uml" else "backend", svc, "application", 360 + i * 280, 160)
            step_lbl = f"step {i + 1}: request" if dtype == "sequence" else ("data flow" if dtype == "dfd" else "associates")
            add_edge(prev, cur, step_lbl)
            prev = cur
        if datastores:
            db = add_node("database", datastores[0], "data", 360 + len(services) * 280, 160)
            add_edge(prev, db, "read/write store", "SQL")

    else:  # container | component
        fe = add_node("frontend", f"{sys_name} Web UI", "presentation", 80, 160)
        entry = fe
        if spec.get("use_api_gateway", True):
            gw = add_node("api_gateway", "API Gateway", "edge", 350, 160, {"ha_enabled": True})
            add_edge(fe, gw, "HTTPS JSON")
            entry = gw
        auth_id = add_node("auth_service", "Auth & RBAC Service", "application", 640, 40, {"replicas": 2})
        add_edge(entry, auth_id, "authenticates", "HTTPS")

        svc_ids = []
        for i, svc in enumerate(services):
            sid = add_node("rest_service", svc, "application", 640, 170 + i * 130, {"replicas": 2})
            add_edge(entry, sid, "dispatches", "HTTPS")
            svc_ids.append(sid)

        if spec.get("use_cache", True) and svc_ids:
            cache_id = add_node("cache", "Distributed Cache", "data", 950, 40)
            add_edge(svc_ids[0], cache_id, "caches", "RESP")

        if spec.get("use_messaging", True) and len(svc_ids) >= 2:
            mq_id = add_node("message_queue", "Async Event Bus", "messaging", 950, 170)
            add_edge(svc_ids[0], mq_id, "publishes", "AMQP")
            add_edge(mq_id, svc_ids[1], "subscribes", "AMQP")

        for j, ds in enumerate(datastores):
            did = add_node("database", ds, "data", 950, 300 + j * 130, {"ha_enabled": True})
            if svc_ids:
                add_edge(svc_ids[j % len(svc_ids)], did, "persists", "SQL")

    return {
        "name": spec["name"],
        "diagram_type": dtype,
        "description": f"Auto-generated {dtype.upper()} diagram for {sys_name}.",
        "components": components,
        "connections": connections,
    }


def codebase_report_to_diagram(scan_report: dict[str, Any], name: str) -> dict[str, Any]:
    modules = scan_report.get("modules", [])[:40]
    edges = scan_report.get("internal_edges", [])
    path_to_id: dict[str, str] = {}
    components: list[dict[str, Any]] = []

    for idx, mod in enumerate(modules):
        cid = str(uuid.uuid4())
        path_to_id[mod["path"]] = cid
        low = mod["path"].lower()
        if any(k in low for k in ("page", "component", "ui", "view", "frontend")):
            ctype, layer = "frontend", "presentation"
        elif any(k in low for k in ("auth", "security", "rbac")):
            ctype, layer = "auth_service", "edge"
        elif any(k in low for k in ("db", "model", "repo", "migration")):
            ctype, layer = "database", "data"
        else:
            ctype, layer = "backend", "application"
        components.append(
            {
                "id": cid,
                "component_type": ctype,
                "name": mod["path"],
                "layer": layer,
                "x": float(80 + (idx % 5) * 260),
                "y": float(80 + (idx // 5) * 140),
                "width": 220.0,
                "height": 96.0,
                "properties_json": {
                    "language": mod["language"],
                    "loc": mod["loc"],
                    "avg_complexity": mod["avg_complexity"],
                },
                "metadata_json": {"source": "codebase_scan"},
            }
        )

    connections = []
    for e in edges:
        s_id = path_to_id.get(e["source"])
        t_id = path_to_id.get(e["target"])
        if s_id and t_id and s_id != t_id:
            connections.append(
                {
                    "id": str(uuid.uuid4()),
                    "source_component_id": s_id,
                    "target_component_id": t_id,
                    "label": "imports",
                    "protocol": "ModuleImport",
                    "direction": "unidirectional",
                    "relationship_type": "depends_on",
                    "properties_json": {},
                }
            )

    laid_out = auto_layout_components(components, connections)
    return {
        "name": name,
        "diagram_type": "component",
        "description": "Generated directly from static codebase import graph.",
        "components": laid_out,
        "connections": connections,
    }
