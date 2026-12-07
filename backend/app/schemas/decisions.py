"""Pydantic schemas for Architecture Decision Records."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

DecisionStatus = Literal["proposed", "accepted", "rejected", "deprecated", "superseded"]


def _clean_tags(tags: list[str]) -> list[str]:
    seen: list[str] = []
    for t in tags:
        t = t.strip().lower()
        if t and t not in seen:
            seen.append(t)
    return seen[:20]


class DecisionCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    context: str = Field(default="", max_length=20000)
    decision: str = Field(default="", max_length=20000)
    consequences: str = Field(default="", max_length=20000)
    tags: list[str] = Field(default_factory=list)
    supersedes_id: str | None = None

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, v: list[str]) -> list[str]:
        return _clean_tags(v)


class DecisionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    context: str | None = Field(default=None, max_length=20000)
    decision: str | None = Field(default=None, max_length=20000)
    consequences: str | None = Field(default=None, max_length=20000)
    tags: list[str] | None = None

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else _clean_tags(v)


class DecisionStatusChange(BaseModel):
    status: DecisionStatus


class DecisionOut(BaseModel):
    id: str
    project_id: str
    number: int
    title: str
    status: DecisionStatus
    context: str
    decision: str
    consequences: str
    tags: list[str]
    supersedes_id: str | None
    created_by: str | None
    created_at: datetime
    updated_at: datetime


class DecisionStats(BaseModel):
    total: int
    by_status: dict[str, int]
    by_tag: dict[str, int]
