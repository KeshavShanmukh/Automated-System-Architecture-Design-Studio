"""Local Architecture Pattern Recommendation Engine covering 14 architectural patterns."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PatternRecommendation:
    pattern_name: str
    fit_score: float
    reasons: list[str] = field(default_factory=list)
    advantages: list[str] = field(default_factory=list)
    disadvantages: list[str] = field(default_factory=list)
    tradeoffs: list[str] = field(default_factory=list)


PATTERN_CATALOG: list[dict[str, Any]] = [
    {
        "name": "Modular Monolith",
        "advantages": [
            "Strong module boundaries with in-process method calls and ACID transactions",
            "Simple single-artifact deployment without distributed network failure modes",
            "Clean path to extract high-load modules into microservices later",
        ],
        "disadvantages": [
            "Cannot scale individual modules independently at the process level",
            "Requires strict architectural governance to prevent cross-module shortcuts",
        ],
        "tradeoffs": [
            "Trades independent per-service runtime scaling for low operational overhead and transactional consistency",
        ],
    },
    {
        "name": "Microservices Architecture",
        "advantages": [
            "Independent deployment, scaling, and technology choice per bounded context",
            "Fault isolation across service boundaries",
        ],
        "disadvantages": [
            "High distributed systems complexity (observability, eventual consistency, network latency)",
            "Significant DevOps, CI/CD, and infrastructure cost for small teams",
        ],
        "tradeoffs": [
            "Trades local transactional simplicity for organizational autonomy and elastic service scaling",
        ],
    },
    {
        "name": "Clean Architecture",
        "advantages": [
            "Core domain entities and use cases remain completely independent of frameworks and databases",
            "High testability through inverted dependency boundaries",
        ],
        "disadvantages": [
            "Higher boilerplate via DTOs, mappers, and port interfaces",
            "Learning curve for junior engineers",
        ],
        "tradeoffs": [
            "Trades initial coding speed for long-term framework independence and domain clarity",
        ],
    },
    {
        "name": "Hexagonal Architecture",
        "advantages": [
            "Explicit Ports and Adapters isolate business logic from external APIs, DBs, and UI",
            "Easy to swap storage or messaging adapters without touching domain rules",
        ],
        "disadvantages": [
            "Requires disciplined interface/adapter separation",
            "May feel over-engineered for simple CRUD services",
        ],
        "tradeoffs": [
            "Trades extra adapter indirection for maximum integration flexibility and test isolation",
        ],
    },
    {
        "name": "Layered Architecture",
        "advantages": [
            "Widely understood separation across Presentation, Business, and Persistence layers",
            "Fast onboarding and straightforward CRUD development",
        ],
        "disadvantages": [
            "Prone to 'sinkhole' pass-through layers and database-driven coupling over time",
        ],
        "tradeoffs": [
            "Trades deep domain isolation for simplicity and rapid initial delivery",
        ],
    },
    {
        "name": "Monolithic Architecture",
        "advantages": [
            "Lowest infrastructure complexity and latency for small teams and MVPs",
            "Unified debugging, profiling, and end-to-end testing",
        ],
        "disadvantages": [
            "Tightly coupled codebase risks slower builds and risky deployments as scope grows",
        ],
        "tradeoffs": [
            "Trades long-term team autonomy for fastest time-to-market and minimal operational cost",
        ],
    },
    {
        "name": "Event-Driven Architecture",
        "advantages": [
            "Temporal decoupling between producers and consumers via asynchronous event streams",
            "Natural fit for audit logs, reactive workflows, and burst traffic smoothing",
        ],
        "disadvantages": [
            "Eventual consistency, duplicate-delivery handling, and harder end-to-end tracing",
        ],
        "tradeoffs": [
            "Trades synchronous request-response predictability for high throughput and loose coupling",
        ],
    },
    {
        "name": "Serverless Architecture",
        "advantages": [
            "Zero server provisioning with automatic scale-to-zero cost efficiency",
            "Ideal for spiky, event-triggered compute tasks",
        ],
        "disadvantages": [
            "Cold start latency, execution duration caps, and vendor/runtime lock-in risks",
        ],
        "tradeoffs": [
            "Trades predictable warm latency and long-lived connections for pay-per-execution elasticity",
        ],
    },
    {
        "name": "Client-Server Architecture",
        "advantages": [
            "Clear boundary between thick/web client presentation and centralized authoritative server",
            "Centralized security policy enforcement and data ownership",
        ],
        "disadvantages": [
            "Server tier can become a bottleneck without caching and horizontal load balancing",
        ],
        "tradeoffs": [
            "Trades peer-to-peer decentralization for straightforward governance and consistent state",
        ],
    },
    {
        "name": "MVC (Model-View-Controller)",
        "advantages": [
            "Clean separation of request routing (Controller), state (Model), and rendering (View)",
            "Supported natively by most web frameworks",
        ],
        "disadvantages": [
            "Controllers often bloat into 'fat controllers' without an explicit service layer",
        ],
        "tradeoffs": [
            "Trades rich client reactivity or deep DDD isolation for mature web conventions",
        ],
    },
    {
        "name": "MVVM (Model-View-ViewModel)",
        "advantages": [
            "Two-way/reactive data binding decouples UI components from business/state logic",
            "Excellent unit testability for ViewModels in rich desktop, mobile, and SPA clients",
        ],
        "disadvantages": [
            "State synchronization overhead for simple static views",
        ],
        "tradeoffs": [
            "Trades minimal UI glue code for clean reactive state management in interactive frontends",
        ],
    },
    {
        "name": "CQRS (Command Query Responsibility Segregation)",
        "advantages": [
            "Independent optimization, indexing, and scaling of read models vs write transactions",
            "Pairs cleanly with high-read-ratio analytics and event sourcing",
        ],
        "disadvantages": [
            "Synchronization lag between write store and read projections; doubled model complexity",
        ],
        "tradeoffs": [
            "Trades single-model simplicity for extreme read/write workload optimization",
        ],
    },
    {
        "name": "Repository Pattern",
        "advantages": [
            "Decouples domain services from ORM/SQL query mechanics",
            "Enables clean in-memory test doubles and centralized query policies",
        ],
        "disadvantages": [
            "Can leak ORM abstractions or add unnecessary wrapping on trivial queries",
        ],
        "tradeoffs": [
            "Trades direct ORM convenience for clean data-access boundaries and testability",
        ],
    },
    {
        "name": "Domain-Driven Design (DDD)",
        "advantages": [
            "Aligns software boundaries with business Bounded Contexts and Ubiquitous Language",
            "Prevents big-ball-of-mud coupling in complex enterprise domains",
        ],
        "disadvantages": [
            "High modeling discipline and domain-expert collaboration required",
        ],
        "tradeoffs": [
            "Trades upfront strategic modeling effort for sustainable evolution in complex domains",
        ],
    },
]


def evaluate_patterns(criteria: dict[str, Any]) -> list[PatternRecommendation]:
    team_size = int(criteria.get("team_size", 8))
    rps = int(criteria.get("expected_rps", 500))
    complexity = criteria.get("domain_complexity", "medium")
    deploy_freq = criteria.get("deployment_frequency", "weekly")
    consistency = criteria.get("consistency_requirement", "strong")
    compliance = criteria.get("compliance_strictness", "medium")
    indep_scale = bool(criteria.get("independent_scaling_needed", False))
    event_workflows = bool(criteria.get("event_driven_workflows", False))
    rw_asymmetry = bool(criteria.get("read_write_asymmetry", False))
    offline_client = bool(criteria.get("offline_or_desktop_client", False))
    budget = criteria.get("budget_constraint", "moderate")

    results: list[PatternRecommendation] = []

    for p in PATTERN_CATALOG:
        name = p["name"]
        score = 52.0
        reasons: list[str] = []

        if name == "Modular Monolith":
            if 3 <= team_size <= 25:
                score += 18
                reasons.append(f"Team size ({team_size}) benefits from strong module boundaries without microservices overhead.")
            if consistency == "strong":
                score += 14
                reasons.append("Strong consistency requirement favors local ACID transactions.")
            if budget in {"tight", "moderate"}:
                score += 10
                reasons.append(f"Budget ({budget}) aligns with single-deployment operational efficiency.")
            if indep_scale and rps > 10000:
                score -= 14

        elif name == "Microservices Architecture":
            if team_size >= 20:
                score += 18
                reasons.append(f"Large engineering team ({team_size}) benefits from autonomous service ownership.")
            else:
                score -= 16
                reasons.append(f"Small team ({team_size}) faces heavy operational tax under microservices.")
            if indep_scale:
                score += 18
                reasons.append("Independent component scaling requirement strongly favors isolated services.")
            if rps >= 5000:
                score += 12
                reasons.append(f"High throughput target ({rps} RPS) benefits from fine-grained horizontal scaling.")
            if deploy_freq in {"daily", "continuous"}:
                score += 8
            if budget == "tight":
                score -= 15

        elif name == "Clean Architecture":
            if complexity in {"high", "very_high"}:
                score += 22
                reasons.append(f"{complexity.replace('_', ' ').title()} domain complexity benefits from framework-agnostic core rules.")
            if compliance == "high":
                score += 12
                reasons.append("Strict compliance benefits from isolated, auditable business use-case boundaries.")
            if team_size >= 5:
                score += 8

        elif name == "Hexagonal Architecture":
            if complexity in {"medium", "high", "very_high"}:
                score += 16
                reasons.append("Ports & Adapters protect core logic across multiple integrations.")
            if compliance == "high":
                score += 12
                reasons.append("Easy mocking/verification of external adapters aids compliance testing.")
            if event_workflows:
                score += 10
                reasons.append("Event consumers and HTTP APIs cleanly plug in as driving adapters.")

        elif name == "Layered Architecture":
            if complexity in {"low", "medium"} and team_size <= 15:
                score += 20
                reasons.append("Straightforward presentation/business/data separation fits moderate complexity well.")
            if budget == "tight":
                score += 10
            if complexity == "very_high":
                score -= 10

        elif name == "Monolithic Architecture":
            if team_size <= 5 and complexity == "low":
                score += 24
                reasons.append(f"Small team ({team_size}) and low domain complexity favor rapid single-unit delivery.")
            elif team_size > 20 or complexity in {"high", "very_high"}:
                score -= 18
                reasons.append("Growing team/domain complexity risks coupling inside an unmodularized monolith.")

        elif name == "Event-Driven Architecture":
            if event_workflows:
                score += 26
                reasons.append("Explicit event-driven workflow need directly matches pub/sub asynchronous processing.")
            if rps >= 2000 or indep_scale:
                score += 12
                reasons.append("Asynchronous buffering absorbs traffic bursts and decouples producers.")
            if consistency == "strong":
                score -= 8
                reasons.append("Strict strong consistency requires careful saga/outbox coordination.")

        elif name == "Serverless Architecture":
            if budget == "tight" and rps < 2000 and event_workflows:
                score += 22
                reasons.append("Event-triggered bursts with tight budget benefit from scale-to-zero execution.")
            if rps >= 15000 and consistency == "strong":
                score -= 12

        elif name == "Client-Server Architecture":
            score += 14
            reasons.append("Centralized API server provides clear security, RBAC, and persistence authority.")
            if compliance in {"medium", "high"}:
                score += 10

        elif name == "MVC (Model-View-Controller)":
            if complexity in {"low", "medium"}:
                score += 15
                reasons.append("Standard request-response workflows map cleanly to Controller/Model/View separation.")

        elif name == "MVVM (Model-View-ViewModel)":
            if offline_client:
                score += 26
                reasons.append("Rich interactive/offline client requires reactive ViewModel state binding.")
            else:
                score += 8
                reasons.append("Useful for stateful SPA frontend presentation tiers.")

        elif name == "CQRS (Command Query Responsibility Segregation)":
            if rw_asymmetry:
                score += 28
                reasons.append("Asymmetric read/write workloads benefit directly from separate read projections.")
            if rps >= 3000:
                score += 10
            if complexity == "low":
                score -= 14

        elif name == "Repository Pattern":
            score += 16
            reasons.append("Encapsulates SQL/ORM persistence behind clean testable data-access interfaces.")
            if complexity in {"medium", "high", "very_high"}:
                score += 10

        elif name == "Domain-Driven Design (DDD)":
            if complexity in {"high", "very_high"}:
                score += 28
                reasons.append("High domain complexity requires explicit Bounded Contexts and Aggregates.")
            if team_size >= 10:
                score += 10
                reasons.append("Bounded contexts align team ownership boundaries cleanly.")
            if complexity == "low":
                score -= 15

        if not reasons:
            reasons.append("Evaluated baseline compatibility against project scale, team, and consistency constraints.")

        bounded_score = round(max(10.0, min(99.0, score)), 1)
        results.append(
            PatternRecommendation(
                pattern_name=name,
                fit_score=bounded_score,
                reasons=reasons,
                advantages=p["advantages"],
                disadvantages=p["disadvantages"],
                tradeoffs=p["tradeoffs"],
            )
        )

    results.sort(key=lambda item: item.fit_score, reverse=True)
    return results
