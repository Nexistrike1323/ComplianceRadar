# Changelog

All notable changes to ComplianceRadar are documented in this file.

## [1.0.0] - 2026-12-06

### Added
- Complete FastAPI backend with 27-table normalized PostgreSQL schema (and portable SQLite test/local store) and Alembic migrations.
- Next.js 14 + TypeScript + Tailwind CSS + Recharts frontend with 20 navigable pages, including 9-step First-Run Setup Wizard, Executive Dashboard (14 DB-backed KPIs, 10 interactive charts), Account Explorer, Account 360, Contact Intelligence, Buying Signals, Evidence Explorer, AI Research Center, Pipeline Generation, Lead Routing, Sales Assistant, HubSpot & Slack Integrations, Automation Center, Debugger & System Diagnostics, System Health, Settings, User Management, and Audit Logs.
- 6-category GTM Buying Signal Engine (Security Hiring, Vendor Evaluation, Funding & Growth, Compliance Initiative, Market Expansion, Security Incident) with TRUE/FALSE/UNKNOWN verification and anti-duplication.
- Deterministic, explainable GTM Scoring Engine with configurable weights and score history.
- Local AI Research Engine powered by Ollama (`qwen2.5:3b` default) with strict JSON schema validation, evidence ID grounding, and prompt-injection defenses.
- Official HubSpot CRM v3 integration with dry-run mode, `Retry-After` handling, idempotency, and field mapping.
- Slack Webhook Alerting with cooldowns, deduplication, and daily top-5 digest.
- 12-stage Automation Pipeline with persistent job locking, retries, scheduling, and stage-level debugging.
- Graphical Windows/Cross-platform Tkinter Launcher & Restricted Local Management Service.
- Automated backend, integration, and frontend test suites.
