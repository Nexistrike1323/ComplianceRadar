# API Reference

Interactive OpenAPI/Swagger documentation is served automatically at `http://localhost:8000/docs` when the backend is running.

Key endpoint groups:
- `/api/auth/*`, `/api/users/*` — Setup, JWT login, RBAC user management
- `/api/dashboard/overview` — 14 KPIs, 10 chart series, activity feeds
- `/api/companies/*` — Discovery, CSV import, enrichment, comparison, Account 360
- `/api/contacts/*` — Contacts and buying committee CRUD
- `/api/signals/*`, `/api/evidence/*` — Evidence submission, 6-category detection, verification
- `/api/scoring/*` — Weights configuration, recalculation, score history
- `/api/ai/*` — Ollama research briefs, sales assistant drafts
- `/api/leads/*`, `/api/routing-rules/*`, `/api/approvals/*` — Inbound webhook, routing, human approvals
- `/api/integrations/*` — HubSpot, Slack, Data Source registry
- `/api/automation/*` — 12-stage pipeline execution, stage retries, schedules
- `/api/diagnostics/*` — System health, logs, API/AI debuggers, root-cause assistant, diagnostic report
- `/api/settings/*` — Company profile, audit logs, backup/restore/export, demo seed/reset
