"""Organization and project workspace Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    slug: str | None = Field(default=None, max_length=100)
    description: str = Field(default="", max_length=2000)


class OrganizationMemberAdd(BaseModel):
    identifier: str = Field(min_length=2, max_length=255)
    role_name: str = Field(default="developer")


class OrganizationOut(BaseModel):
    id: str
    name: str
    slug: str
    description: str
    created_at: datetime


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=4000)
    organization_id: str | None = None
    visibility: str = Field(default="private", pattern=r"^(private|organization|public)$")
    architecture_pattern: str = Field(default="unspecified", max_length=80)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    visibility: str | None = Field(default=None, pattern=r"^(private|organization|public)$")
    architecture_pattern: str | None = Field(default=None, max_length=80)
    status: str | None = Field(default=None, pattern=r"^(active|archived)$")


class ProjectMemberAdd(BaseModel):
    identifier: str = Field(min_length=2, max_length=255)
    role_name: str = Field(default="developer")


class ProjectMemberOut(BaseModel):
    user_id: str
    username: str
    email: str
    full_name: str
    role_name: str
    added_at: datetime


class ProjectOut(BaseModel):
    id: str
    organization_id: str | None
    owner_id: str
    name: str
    slug: str
    description: str
    status: str
    visibility: str
    architecture_pattern: str
    created_at: datetime
    updated_at: datetime


class ProjectImportRequest(BaseModel):
    bundle: dict[str, Any]
