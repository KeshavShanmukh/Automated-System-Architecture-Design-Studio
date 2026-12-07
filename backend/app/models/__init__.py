"""Aggregate ORM model exports for Alembic and SQLAlchemy metadata discovery."""

from app.models.analysis import (
    AnalysisResult,
    ArchitectureIssue,
    CodebaseScan,
    DependencyRecord,
    DocumentationRecord,
    Recommendation,
)
from app.models.architecture import (
    ArchitectureComponent,
    ArchitectureConnection,
    ArchitectureDiagram,
    ArchitectureVersion,
)
from app.models.auth import (
    LoginAttempt,
    Passkey,
    PasswordResetToken,
    Permission,
    Role,
    RolePermission,
    Session,
    User,
    UserRole,
    WebAuthnChallenge,
)
from app.models.decisions import ArchitectureDecision
from app.models.governance import AuditLog, BackgroundJob, Notification
from app.models.workspace import Organization, OrganizationMember, Project, ProjectMember

__all__ = [
    "User",
    "Role",
    "Permission",
    "UserRole",
    "RolePermission",
    "Passkey",
    "WebAuthnChallenge",
    "Session",
    "LoginAttempt",
    "PasswordResetToken",
    "Organization",
    "OrganizationMember",
    "Project",
    "ProjectMember",
    "ArchitectureDiagram",
    "ArchitectureComponent",
    "ArchitectureConnection",
    "ArchitectureVersion",
    "ArchitectureDecision",
    "AnalysisResult",
    "ArchitectureIssue",
    "Recommendation",
    "DependencyRecord",
    "DocumentationRecord",
    "CodebaseScan",
    "AuditLog",
    "Notification",
    "BackgroundJob",
]
