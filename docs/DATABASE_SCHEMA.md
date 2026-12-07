# Database Schema (27 Normalized Tables)

All tables use UUID primary keys, foreign key constraints, unique constraints, indexes, and UTC timestamps (`backend/app/db/models.py` and `backend/migrations/versions/0001_initial_schema.py`):
- **Identity & RBAC**: `users`, `roles`, `permissions`
- **Accounts & Discovery**: `companies`, `company_domains`, `source_registry`, `company_sources`
- **Contacts**: `contacts`, `buying_committees`
- **Signals & Evidence**: `evidence_documents`, `signal_observations`
- **Scoring & Sales**: `account_scores`, `score_history`, `sales_recommendations`, `lead_records`, `routing_rules`, `ai_research_briefs`
- **Integrations & Approvals**: `crm_sync_records`, `alert_records`, `integration_configs`, `approval_records`
- **Automation & Observability**: `pipeline_runs`, `pipeline_stages`, `scheduled_jobs`, `system_logs`, `audit_logs`, `diagnostic_events`
