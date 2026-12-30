# SimpleTool SaaS Platform

Modular multi-tenant SaaS backend implementing workspace management, hashed API keys, third-party integration connections, and event-driven workflow automation modules.

## Architecture

```mermaid
flowchart LR
    API["REST API"] --> PS["PlatformService"]
    PS --> WS["Workspaces & API Keys\n(SHA-256 hashed)"]
    PS --> INT["Integrations Registry\n(Slack, Notion, Webhook, Email)"]
    PS --> AUT["Automation Rule Engine"]
    AUT --> LOG["Execution Run Logs"]
    WS & INT & AUT & LOG --> DB["SQLite Persistence"]
```

## Features

- **Multi-Tenant Workspaces:** Manage isolated workspaces across `starter`, `growth`, and `enterprise` plans.
- **API Key Management:** Issues prefixed API keys (`st_live_...`) storing only SHA-256 hashes for verification.
- **Integration Connections:** Register Slack, Notion, email, and webhook connectors scoped per workspace.
- **Workflow Automation Engine:** Attach trigger-to-action rules (`notify`, `create_task`, `dispatch_webhook`, `transform_record`) and inspect full execution run histories.

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Interactive OpenAPI docs are available at `http://localhost:8000/docs`.

## Testing

```bash
pytest -v
```

## License

MIT — Copyright (c) 2026 Sandeep Dwivedi.
