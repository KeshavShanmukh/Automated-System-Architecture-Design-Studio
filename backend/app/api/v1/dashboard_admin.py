"""Real DB-driven Dashboard Analytics, Notifications, Jobs, and Enterprise Administration Router."""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentContext, get_current_context, require_permissions
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.db.base import utcnow
from app.db.session import get_db
from app.engines.loc_metrics.service import get_platform_loc_report
from app.models.analysis import AnalysisResult, DependencyRecord
from app.models.auth import User, UserRole
from app.models.governance import Notification
from app.repositories.analysis_repo import AnalysisRepository
from app.repositories.architecture_repo import ArchitectureRepository
from app.repositories.auth_repo import AuthRepository
from app.repositories.workspace_repo import WorkspaceRepository
from app.schemas.architecture import AdminRoleAssignRequest
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService

router = APIRouter(tags=["Dashboard & Administration"])


@router.get("/health")
async def health_check():
    return {"status": "ok", "service": "asads-backend"}


@router.get("/dashboard/summary")
async def dashboard_summary(
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    ws_repo = WorkspaceRepository(db)
    arch_repo = ArchitectureRepository(db)
    an_repo = AnalysisRepository(db)

    projects = await ws_repo.list_projects_for_user(ctx.user.id, ctx.is_admin)
    project_ids = [p.id for p in projects]

    total_diagrams = 0
    if project_ids:
        for pid in project_ids:
            total_diagrams += len(await arch_repo.list_diagrams(pid))

    analyses: list[AnalysisResult] = []
    for pid in project_ids[:25]:
        analyses.extend(await an_repo.list_project_analyses(pid))
    analyses.sort(key=lambda a: a.created_at, reverse=True)

    avg_health = round(sum(a.health_score for a in analyses) / len(analyses), 1) if analyses else 0.0
    critical_issues = sum(
        sum(1 for i in a.issues if i.severity in {"critical", "high"} and i.status == "open")
        for a in analyses
    )
    dep_count = int(
        (
            await db.execute(
                select(func.count(DependencyRecord.id)).where(
                    DependencyRecord.project_id.in_(project_ids) if project_ids else False
                )
            )
        ).scalar_one()
    ) if project_ids else 0

    circular_dep_count = int(
        (
            await db.execute(
                select(func.count(DependencyRecord.id)).where(
                    DependencyRecord.project_id.in_(project_ids) if project_ids else False,
                    DependencyRecord.is_circular.is_(True),
                )
            )
        ).scalar_one()
    ) if project_ids else 0

    pattern_dist = Counter(p.architecture_pattern or "unspecified" for p in projects)
    recent_logs = await an_repo.list_audit_logs(limit=12)

    return {
        "total_projects": len(projects),
        "total_diagrams": total_diagrams,
        "average_health_score": avg_health,
        "critical_issues": critical_issues,
        "dependency_stats": {"total_edges": dep_count, "circular_edges": circular_dep_count},
        "pattern_distribution": [{"pattern": k, "count": v} for k, v in pattern_dist.items()],
        "recent_analyses": [
            {
                "id": a.id,
                "project_id": a.project_id,
                "health_score": a.health_score,
                "risk_level": a.risk_level,
                "issue_count": len(a.issues),
                "created_at": a.created_at,
            }
            for a in analyses[:8]
        ],
        "recent_activity": [
            {
                "id": l.id,
                "action": l.action,
                "resource_type": l.resource_type,
                "resource_id": l.resource_id,
                "created_at": l.created_at,
            }
            for l in recent_logs
        ],
    }


@router.get("/notifications")
async def list_notifications(
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    rows = await AnalysisRepository(db).list_notifications(ctx.user.id)
    return [
        {
            "id": n.id,
            "type": n.type,
            "title": n.title,
            "message": n.message,
            "link": n.link,
            "read_at": n.read_at,
            "created_at": n.created_at,
        }
        for n in rows
    ]


@router.post("/notifications/{notif_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_notification_read(
    notif_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    n = await db.get(Notification, notif_id)
    if n and n.user_id == ctx.user.id:
        n.read_at = utcnow()
        await db.commit()


@router.get("/jobs")
async def list_jobs(
    project_id: str | None = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: AsyncSession = Depends(get_db),
):
    rows = await AnalysisRepository(db).list_jobs(project_id=project_id)
    return [
        {
            "id": j.id,
            "project_id": j.project_id,
            "job_type": j.job_type,
            "status": j.status,
            "progress_pct": j.progress_pct,
            "result": j.result_json,
            "error_message": j.error_message,
            "created_at": j.created_at,
            "finished_at": j.finished_at,
        }
        for j in rows
    ]


# --- Enterprise Administration ---
@router.get("/admin/users")
async def admin_list_users(
    ctx: CurrentContext = Depends(require_permissions("admin:users")),
    db: AsyncSession = Depends(get_db),
):
    users = await AuthRepository(db).list_users()
    return [
        {
            "id": u.id,
            "email": u.email,
            "username": u.username,
            "full_name": u.full_name,
            "is_active": u.is_active,
            "totp_enabled": u.totp_enabled,
            "failed_attempts": u.failed_attempts,
            "locked_until": u.locked_until,
            "roles": [ur.role.name for ur in u.user_roles if ur.role],
            "created_at": u.created_at,
        }
        for u in users
    ]


@router.get("/admin/roles")
async def admin_list_roles(
    ctx: CurrentContext = Depends(require_permissions("admin:users")),
    db: AsyncSession = Depends(get_db),
):
    roles = await AuthRepository(db).list_roles()
    return [{"id": r.id, "name": r.name, "display_name": r.display_name, "description": r.description} for r in roles]


@router.post("/admin/users/{user_id}/roles")
async def admin_assign_role(
    user_id: str,
    payload: AdminRoleAssignRequest,
    ctx: CurrentContext = Depends(require_permissions("admin:users")),
    db: AsyncSession = Depends(get_db),
):
    repo = AuthRepository(db)
    user = await repo.get_user_by_id(user_id)
    if not user:
        raise NotFoundError("User")
    role = await repo.get_role_by_name(payload.role_name)
    if not role:
        raise ValidationDomainError(f"Unknown role: {payload.role_name}")

    for existing in list(user.user_roles):
        await db.delete(existing)
    await db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id, assigned_by=ctx.user.id))
    await AuditService(db).log("admin.role_assigned", "user", user.id, actor_user_id=ctx.user.id, details={"role": role.name})
    await db.commit()
    return {"user_id": user.id, "role": role.name}


@router.post("/admin/users/{user_id}/unlock")
async def admin_unlock_user(
    user_id: str,
    ctx: CurrentContext = Depends(require_permissions("admin:users")),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user:
        raise NotFoundError("User")
    user.failed_attempts = 0
    user.locked_until = None
    user.is_active = True
    await AuditService(db).log("admin.user_unlocked", "user", user.id, actor_user_id=ctx.user.id)
    await db.commit()
    return {"user_id": user.id, "status": "unlocked"}


@router.get("/admin/recovery-requests")
async def admin_list_recovery_requests(
    ctx: CurrentContext = Depends(require_permissions("admin:users")),
    db: AsyncSession = Depends(get_db),
):
    rows = await AuthRepository(db).list_pending_reset_requests()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "status": r.status,
            "delivery_mode": r.delivery_mode,
            "expires_at": r.expires_at,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/admin/recovery-requests/{request_id}/approve")
async def admin_approve_recovery(
    request_id: str,
    ctx: CurrentContext = Depends(require_permissions("admin:users")),
    db: AsyncSession = Depends(get_db),
):
    return await AuthService(db).approve_password_reset(request_id, ctx.user)


@router.get("/admin/audit-logs")
async def admin_audit_logs(
    action: str | None = None,
    limit: int = 100,
    ctx: CurrentContext = Depends(require_permissions("admin:audit")),
    db: AsyncSession = Depends(get_db),
):
    rows = await AnalysisRepository(db).list_audit_logs(limit=min(limit, 500), action=action)
    return [
        {
            "id": l.id,
            "actor_user_id": l.actor_user_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "ip_address": l.ip_address,
            "details": l.details_json,
            "created_at": l.created_at,
        }
        for l in rows
    ]


@router.get("/admin/loc-report")
async def admin_loc_report(ctx: CurrentContext = Depends(require_permissions("admin:audit"))):
    return get_platform_loc_report()
