"""Tests for workspaces, hashed API keys, integrations, and automation execution."""

from __future__ import annotations

from app.db import Database
from app.schemas import AutomationRuleCreate, EventDispatch, IntegrationCreate, WorkspaceCreate
from app.services.platform_service import PlatformService


def test_workspace_integrations_and_automation_dispatch() -> None:
    svc = PlatformService(Database(":memory:"))
    ws = svc.create_workspace(WorkspaceCreate(name="Acme Ops", slug="acme-ops", plan="growth"))

    issued = svc.issue_api_key(ws["id"], label="ci-runner")
    assert issued["api_key"].startswith("st_live_")
    verified = svc.verify_api_key(issued["api_key"])
    assert verified is not None and verified["workspace_id"] == ws["id"]
    assert svc.verify_api_key("st_live_invalid") is None

    slack = svc.connect_integration(
        ws["id"],
        IntegrationCreate(provider="slack", display_name="Ops Slack", config={"channel": "#alerts"}),
    )
    svc.create_rule(
        ws["id"],
        AutomationRuleCreate(
            name="Alert on signup",
            trigger_event="user.signup",
            action_type="notify",
            integration_id=slack["id"],
            action_config={"channel": "#growth"},
        ),
    )
    svc.create_rule(
        ws["id"],
        AutomationRuleCreate(
            name="Create onboarding task",
            trigger_event="user.signup",
            action_type="create_task",
            action_config={"title_prefix": "Onboard"},
        ),
    )

    dispatch = svc.dispatch_event(
        ws["id"],
        EventDispatch(event_type="user.signup", payload={"subject": "Northstar Corp", "plan": "growth"}),
    )
    assert dispatch["rules_matched"] == 2
    runs = svc.list_runs(ws["id"])
    assert len(runs) == 2
    assert all(r["status"] == "succeeded" for r in runs)
