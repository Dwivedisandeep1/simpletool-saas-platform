"""Core SaaS backend services: workspaces, API keys, integrations, and workflow automation."""

from __future__ import annotations

import hashlib
import json
import secrets
from typing import Any

from app.db import Database, utc_now
from app.schemas import AutomationRuleCreate, EventDispatch, IntegrationCreate, WorkspaceCreate


class PlatformService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create_workspace(self, payload: WorkspaceCreate) -> dict[str, Any]:
        with self.db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO workspaces (name, slug, plan, created_at) VALUES (?, ?, ?, ?)",
                (payload.name, payload.slug, payload.plan, utc_now()),
            )
            row = conn.execute("SELECT * FROM workspaces WHERE id = ?", (int(cur.lastrowid),)).fetchone()
        return dict(row)

    def list_workspaces(self) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM workspaces ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

    def issue_api_key(self, workspace_id: int, label: str = "default") -> dict[str, Any]:
        self._require_workspace(workspace_id)
        raw_key = f"st_live_{secrets.token_urlsafe(24)}"
        key_prefix = raw_key[:14]
        key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        with self.db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO api_keys (workspace_id, label, key_prefix, key_hash, created_at) VALUES (?, ?, ?, ?, ?)",
                (workspace_id, label, key_prefix, key_hash, utc_now()),
            )
        return {
            "id": int(cur.lastrowid),
            "workspace_id": workspace_id,
            "label": label,
            "key_prefix": key_prefix,
            "api_key": raw_key,
        }

    def verify_api_key(self, raw_key: str) -> dict[str, Any] | None:
        key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT id, workspace_id, label, key_prefix FROM api_keys WHERE key_hash = ?",
                (key_hash,),
            ).fetchone()
        return dict(row) if row else None

    def connect_integration(self, workspace_id: int, payload: IntegrationCreate) -> dict[str, Any]:
        self._require_workspace(workspace_id)
        with self.db.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO integrations (workspace_id, provider, display_name, config_json, status, created_at)
                VALUES (?, ?, ?, ?, 'connected', ?)
                """,
                (workspace_id, payload.provider, payload.display_name, json.dumps(payload.config), utc_now()),
            )
            row = conn.execute("SELECT * FROM integrations WHERE id = ?", (int(cur.lastrowid),)).fetchone()
        return self._serialize_integration(row)

    def create_rule(self, workspace_id: int, payload: AutomationRuleCreate) -> dict[str, Any]:
        self._require_workspace(workspace_id)
        with self.db.connect() as conn:
            if payload.integration_id is not None:
                integ = conn.execute(
                    "SELECT id FROM integrations WHERE id = ? AND workspace_id = ?",
                    (payload.integration_id, workspace_id),
                ).fetchone()
                if integ is None:
                    raise KeyError(f"Integration {payload.integration_id} not found in workspace {workspace_id}")
            cur = conn.execute(
                """
                INSERT INTO automation_rules (
                    workspace_id, integration_id, name, trigger_event, action_type,
                    action_config_json, enabled, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    workspace_id,
                    payload.integration_id,
                    payload.name,
                    payload.trigger_event,
                    payload.action_type,
                    json.dumps(payload.action_config),
                    utc_now(),
                ),
            )
            row = conn.execute("SELECT * FROM automation_rules WHERE id = ?", (int(cur.lastrowid),)).fetchone()
        return self._serialize_rule(row)

    def dispatch_event(self, workspace_id: int, event: EventDispatch) -> dict[str, Any]:
        self._require_workspace(workspace_id)
        with self.db.connect() as conn:
            rules = conn.execute(
                """
                SELECT r.*, i.provider AS integration_provider
                FROM automation_rules r
                LEFT JOIN integrations i ON i.id = r.integration_id
                WHERE r.workspace_id = ? AND r.trigger_event = ? AND r.enabled = 1
                """,
                (workspace_id, event.event_type),
            ).fetchall()

        executed: list[dict[str, Any]] = []
        for rule in rules:
            action_config = json.loads(rule["action_config_json"])
            outcome = self._execute_action(
                action_type=rule["action_type"],
                provider=rule["integration_provider"],
                action_config=action_config,
                payload=event.payload,
            )
            with self.db.connect() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO automation_runs (
                        rule_id, workspace_id, trigger_event, payload_json, result_json, status, executed_at
                    ) VALUES (?, ?, ?, ?, ?, 'succeeded', ?)
                    """,
                    (
                        rule["id"],
                        workspace_id,
                        event.event_type,
                        json.dumps(event.payload),
                        json.dumps(outcome),
                        utc_now(),
                    ),
                )
                executed.append({"run_id": int(cur.lastrowid), "rule_id": rule["id"], "outcome": outcome})

        return {"event_type": event.event_type, "rules_matched": len(executed), "runs": executed}

    def list_runs(self, workspace_id: int) -> list[dict[str, Any]]:
        self._require_workspace(workspace_id)
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM automation_runs WHERE workspace_id = ? ORDER BY id DESC",
                (workspace_id,),
            ).fetchall()
        return [
            {
                **dict(r),
                "payload": json.loads(r["payload_json"]),
                "result": json.loads(r["result_json"]),
            }
            for r in rows
        ]

    def _require_workspace(self, workspace_id: int) -> None:
        with self.db.connect() as conn:
            row = conn.execute("SELECT id FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
        if row is None:
            raise KeyError(f"Workspace {workspace_id} not found")

    @staticmethod
    def _execute_action(
        *,
        action_type: str,
        provider: str | None,
        action_config: dict[str, Any],
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        if action_type == "notify":
            channel = action_config.get("channel", "#general")
            return {"delivered": True, "provider": provider or "internal", "channel": channel, "summary": payload}
        if action_type == "create_task":
            title = action_config.get("title_prefix", "Task") + ": " + str(payload.get("subject", "New item"))
            return {"task_created": True, "title": title, "provider": provider or "internal"}
        if action_type == "dispatch_webhook":
            return {"queued": True, "target": action_config.get("url", ""), "payload_keys": sorted(payload.keys())}
        fields = action_config.get("keep_fields") or list(payload.keys())
        return {"transformed": {k: payload[k] for k in fields if k in payload}}

    @staticmethod
    def _serialize_integration(row: Any) -> dict[str, Any]:
        return {
            "id": row["id"],
            "workspace_id": row["workspace_id"],
            "provider": row["provider"],
            "display_name": row["display_name"],
            "config": json.loads(row["config_json"]),
            "status": row["status"],
            "created_at": row["created_at"],
        }

    @staticmethod
    def _serialize_rule(row: Any) -> dict[str, Any]:
        return {
            "id": row["id"],
            "workspace_id": row["workspace_id"],
            "integration_id": row["integration_id"],
            "name": row["name"],
            "trigger_event": row["trigger_event"],
            "action_type": row["action_type"],
            "action_config": json.loads(row["action_config_json"]),
            "enabled": bool(row["enabled"]),
            "created_at": row["created_at"],
        }
