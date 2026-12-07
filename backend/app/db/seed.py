"""Database initialization and idempotent seeding of system RBAC roles and permissions."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth import Permission, Role, RolePermission
from app.security.rbac import ROLE_PERMISSION_MAP, SYSTEM_PERMISSIONS, SYSTEM_ROLES


async def seed_rbac(session: AsyncSession) -> None:
    existing_perms = {
        p.code: p for p in (await session.execute(select(Permission))).scalars().all()
    }
    for code, resource, action, desc in SYSTEM_PERMISSIONS:
        if code not in existing_perms:
            perm = Permission(code=code, resource=resource, action=action, description=desc)
            session.add(perm)
            existing_perms[code] = perm
    await session.flush()

    existing_roles = {
        r.name: r for r in (await session.execute(select(Role))).scalars().all()
    }
    for name, info in SYSTEM_ROLES.items():
        if name not in existing_roles:
            role = Role(
                name=name,
                display_name=info["display_name"],
                description=info["description"],
                is_system=True,
            )
            session.add(role)
            existing_roles[name] = role
    await session.flush()

    existing_mappings = set(
        (rp.role_id, rp.permission_id)
        for rp in (await session.execute(select(RolePermission))).scalars().all()
    )
    for role_name, perm_codes in ROLE_PERMISSION_MAP.items():
        role = existing_roles[role_name]
        for code in perm_codes:
            perm = existing_perms[code]
            if (role.id, perm.id) not in existing_mappings:
                session.add(RolePermission(role_id=role.id, permission_id=perm.id))
                existing_mappings.add((role.id, perm.id))

    await session.commit()
