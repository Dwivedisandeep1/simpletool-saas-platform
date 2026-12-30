"""Pydantic schemas for SimpleTool SaaS Platform."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    slug: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    plan: Literal["starter", "growth", "enterprise"] = "starter"


class IntegrationCreate(BaseModel):
    provider: Literal["slack", "notion", "webhook", "email"]
    display_name: str = Field(..., min_length=2, max_length=100)
    config: dict[str, Any] = Field(default_factory=dict)


class AutomationRuleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    trigger_event: str = Field(..., min_length=2, max_length=100)
    action_type: Literal["notify", "create_task", "dispatch_webhook", "transform_record"]
    integration_id: int | None = None
    action_config: dict[str, Any] = Field(default_factory=dict)


class EventDispatch(BaseModel):
    event_type: str = Field(..., min_length=2, max_length=100)
    payload: dict[str, Any] = Field(default_factory=dict)
