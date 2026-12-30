"""FastAPI entrypoint for the SimpleTool SaaS Platform backend."""

from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException

from app.db import Database
from app.schemas import AutomationRuleCreate, EventDispatch, IntegrationCreate, WorkspaceCreate
from app.services.platform_service import PlatformService

service = PlatformService(Database(os.getenv("DATABASE_PATH", "data/simpletool.db")))
app = FastAPI(
    title="SimpleTool SaaS Platform",
    description="Modular multi-tenant SaaS backend for integrations, API keys, and workflow automations.",
    version="1.0.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/workspaces", status_code=201)
def create_workspace(payload: WorkspaceCreate) -> dict:
    try:
        return service.create_workspace(payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/workspaces")
def list_workspaces() -> list[dict]:
    return service.list_workspaces()


@app.post("/api/workspaces/{workspace_id}/keys", status_code=201)
def create_api_key(workspace_id: int, label: str = "default") -> dict:
    try:
        return service.issue_api_key(workspace_id, label=label)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/workspaces/{workspace_id}/integrations", status_code=201)
def connect_integration(workspace_id: int, payload: IntegrationCreate) -> dict:
    try:
        return service.connect_integration(workspace_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/workspaces/{workspace_id}/rules", status_code=201)
def create_rule(workspace_id: int, payload: AutomationRuleCreate) -> dict:
    try:
        return service.create_rule(workspace_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/workspaces/{workspace_id}/events")
def dispatch_event(workspace_id: int, payload: EventDispatch) -> dict:
    try:
        return service.dispatch_event(workspace_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/workspaces/{workspace_id}/runs")
def list_runs(workspace_id: int) -> list[dict]:
    try:
        return service.list_runs(workspace_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
