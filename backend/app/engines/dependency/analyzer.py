"""NetworkX-based software dependency analyzer: cycles, depth, coupling, orphans, and risk scoring."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import networkx as nx


@dataclass
class ComponentMetric:
    component_id: str
    name: str
    component_type: str
    layer: str
    fan_in: int
    fan_out: int
    instability: float
    depth: int
    betweenness: float
    is_isolated: bool
    in_cycle: bool


@dataclass
class EdgeDependencyMetric:
    source_id: str
    source_name: str
    target_id: str
    target_name: str
    relationship_type: str
    protocol: str
    depth: int
    is_circular: bool
    risk_score: float


@dataclass
class DependencyReport:
    node_count: int
    edge_count: int
    density: float
    max_depth: int
    cycles: list[list[str]] = field(default_factory=list)
    unused_components: list[dict[str, str]] = field(default_factory=list)
    component_metrics: list[ComponentMetric] = field(default_factory=list)
    edge_metrics: list[EdgeDependencyMetric] = field(default_factory=list)
    overall_coupling_index: float = 0.0
    overall_risk_score: float = 0.0


def analyze_dependencies(components: list[dict[str, Any]], connections: list[dict[str, Any]]) -> DependencyReport:
    graph = nx.DiGraph()
    comp_by_id: dict[str, dict[str, Any]] = {}

    for comp in components:
        cid = str(comp["id"])
        comp_by_id[cid] = comp
        graph.add_node(cid, **comp)

    for conn in connections:
        src = str(conn["source_component_id"])
        tgt = str(conn["target_component_id"])
        if src in comp_by_id and tgt in comp_by_id:
            graph.add_edge(src, tgt, **conn)

    raw_cycles = list(nx.simple_cycles(graph)) if graph.number_of_nodes() > 0 else []
    cycle_nodes = {nid for cyc in raw_cycles for nid in cyc}
    named_cycles = [[comp_by_id[nid]["name"] for nid in cyc] for cyc in raw_cycles[:25]]

    cycle_edges: set[tuple[str, str]] = set()
    for cyc in raw_cycles:
        for i in range(len(cyc)):
            u = cyc[i]
            v = cyc[(i + 1) % len(cyc)]
            cycle_edges.add((u, v))

    # Compute shortest path depths from entry nodes (in_degree == 0)
    roots = [n for n in graph.nodes if graph.in_degree(n) == 0]
    if not roots and graph.number_of_nodes() > 0:
        roots = [next(iter(graph.nodes))]

    depths: dict[str, int] = {n: 0 for n in graph.nodes}
    for root in roots:
        lengths = nx.single_source_shortest_path_length(graph, root)
        for node_id, dist in lengths.items():
            depths[node_id] = max(depths[node_id], dist)

    betweenness = nx.betweenness_centrality(graph) if graph.number_of_nodes() > 2 else {n: 0.0 for n in graph.nodes}

    comp_metrics: list[ComponentMetric] = []
    unused: list[dict[str, str]] = []
    instabilities: list[float] = []

    for cid, comp in comp_by_id.items():
        fan_in = graph.in_degree(cid)
        fan_out = graph.out_degree(cid)
        total_deg = fan_in + fan_out
        instability = round(fan_out / total_deg, 3) if total_deg > 0 else 0.0
        instabilities.append(instability)
        is_isolated = total_deg == 0 and comp.get("component_type") != "group"
        if is_isolated:
            unused.append({"id": cid, "name": comp["name"], "component_type": comp.get("component_type", "")})
        comp_metrics.append(
            ComponentMetric(
                component_id=cid,
                name=comp["name"],
                component_type=comp.get("component_type", "service"),
                layer=comp.get("layer", "application"),
                fan_in=fan_in,
                fan_out=fan_out,
                instability=instability,
                depth=depths.get(cid, 0),
                betweenness=round(float(betweenness.get(cid, 0.0)), 3),
                is_isolated=is_isolated,
                in_cycle=cid in cycle_nodes,
            )
        )

    edge_metrics: list[EdgeDependencyMetric] = []
    edge_risks: list[float] = []
    for conn in connections:
        src = str(conn["source_component_id"])
        tgt = str(conn["target_component_id"])
        if src not in comp_by_id or tgt not in comp_by_id:
            continue
        is_cyc = (src, tgt) in cycle_edges
        tgt_fan_in = graph.in_degree(tgt)
        src_fan_out = graph.out_degree(src)
        depth_val = depths.get(tgt, 1)
        risk = min(
            100.0,
            (45.0 if is_cyc else 0.0)
            + min(25.0, tgt_fan_in * 5.0)
            + min(15.0, src_fan_out * 3.0)
            + min(15.0, depth_val * 2.5),
        )
        edge_risks.append(risk)
        edge_metrics.append(
            EdgeDependencyMetric(
                source_id=src,
                source_name=comp_by_id[src]["name"],
                target_id=tgt,
                target_name=comp_by_id[tgt]["name"],
                relationship_type=conn.get("relationship_type", "calls"),
                protocol=conn.get("protocol", "HTTPS"),
                depth=depth_val,
                is_circular=is_cyc,
                risk_score=round(risk, 2),
            )
        )

    node_count = graph.number_of_nodes()
    edge_count = graph.number_of_edges()
    density = round(float(nx.density(graph)), 4) if node_count > 1 else 0.0
    max_depth = max(depths.values(), default=0)
    avg_coupling = round(
        (sum(m.fan_in + m.fan_out for m in comp_metrics) / max(1, node_count)),
        2,
    )
    overall_risk = round(
        min(
            100.0,
            (len(named_cycles) * 18.0)
            + (sum(edge_risks) / max(1, len(edge_risks)) * 0.55)
            + (len(unused) * 4.0),
        ),
        2,
    )

    return DependencyReport(
        node_count=node_count,
        edge_count=edge_count,
        density=density,
        max_depth=max_depth,
        cycles=named_cycles,
        unused_components=unused,
        component_metrics=comp_metrics,
        edge_metrics=edge_metrics,
        overall_coupling_index=avg_coupling,
        overall_risk_score=overall_risk,
    )
