"""Role-Based Access Control (RBAC) definitions and permission taxonomy."""

from __future__ import annotations

SYSTEM_ROLES: dict[str, dict] = {
    "super_admin": {
        "display_name": "Super Administrator",
        "description": "Full platform, security policy, organization, and user administration authority.",
    },
    "admin": {
        "display_name": "Administrator",
        "description": "Organization, user management, recovery approval, and audit log oversight.",
    },
    "software_architect": {
        "display_name": "Software Architect",
        "description": "Create/modify architectures, run analyses, generate docs, manage versions.",
    },
    "developer": {
        "display_name": "Developer",
        "description": "Design diagrams, analyze codebases, inspect dependencies, view documentation.",
    },
    "project_manager": {
        "display_name": "Project Manager",
        "description": "Manage projects, team members, reports, and architecture reviews.",
    },
    "viewer": {
        "display_name": "Viewer",
        "description": "Read-only access to shared projects, diagrams, analyses, and reports.",
    },
}

SYSTEM_PERMISSIONS: list[tuple[str, str, str, str]] = [
    ("project:read", "project", "read", "View projects and workspace metadata"),
    ("project:write", "project", "write", "Create, edit, duplicate, and archive projects"),
    ("project:delete", "project", "delete", "Delete projects permanently"),
    ("project:members", "project", "members", "Manage project collaborators and roles"),
    ("diagram:read", "diagram", "read", "View architecture diagrams"),
    ("diagram:write", "diagram", "write", "Edit, auto-layout, and generate diagrams"),
    ("analysis:run", "analysis", "run", "Run architecture, dependency, and codebase analysis"),
    ("recommendation:run", "recommendation", "run", "Evaluate and save pattern recommendations"),
    ("docs:generate", "docs", "generate", "Generate and export technical documentation"),
    ("version:manage", "version", "manage", "Create and restore architecture snapshots"),
    ("org:manage", "org", "manage", "Create and manage organizations"),
    ("admin:users", "admin", "users", "Manage users, roles, account unlocks, and recovery"),
    ("admin:audit", "admin", "audit", "Inspect platform audit logs and LOC reports"),
    ("admin:system", "admin", "system", "Configure platform-level policies and super admin controls"),
]

ROLE_PERMISSION_MAP: dict[str, list[str]] = {
    "super_admin": [p[0] for p in SYSTEM_PERMISSIONS],
    "admin": [
        "project:read",
        "project:write",
        "project:delete",
        "project:members",
        "diagram:read",
        "diagram:write",
        "analysis:run",
        "recommendation:run",
        "docs:generate",
        "version:manage",
        "org:manage",
        "admin:users",
        "admin:audit",
    ],
    "software_architect": [
        "project:read",
        "project:write",
        "project:members",
        "diagram:read",
        "diagram:write",
        "analysis:run",
        "recommendation:run",
        "docs:generate",
        "version:manage",
        "org:manage",
    ],
    "developer": [
        "project:read",
        "project:write",
        "diagram:read",
        "diagram:write",
        "analysis:run",
        "recommendation:run",
        "docs:generate",
        "version:manage",
    ],
    "project_manager": [
        "project:read",
        "project:write",
        "project:members",
        "diagram:read",
        "analysis:run",
        "recommendation:run",
        "docs:generate",
    ],
    "viewer": [
        "project:read",
        "diagram:read",
    ],
}
