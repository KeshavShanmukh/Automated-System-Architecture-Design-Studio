"""Audit logging and user notification service."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.governance import AuditLog, Notification


class AuditService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def log(
        self,
        action: str,
        resource_type: str,
        resource_id: str = "",
        actor_user_id: str | None = None,
        organization_id: str | None = None,
        ip_address: str = "",
        details: dict | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            details_json=details or {},
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def notify(
        self,
        user_id: str,
        title: str,
        message: str,
        notif_type: str = "info",
        link: str = "",
    ) -> Notification:
        notif = Notification(
            user_id=user_id,
            type=notif_type,
            title=title,
            message=message,
            link=link,
        )
        self.session.add(notif)
        await self.session.flush()
        return notif
