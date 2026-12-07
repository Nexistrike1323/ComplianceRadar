"""
Transactional SQLite System-of-Record Store mirroring all 27 PostgreSQL tables.
Used for zero-dependency local/portable mode and automated test suites, while
production PostgreSQL 16+ deployments use SQLAlchemy 2.0 + Alembic migrations.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from app.core.config import get_settings


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_uuid_str() -> str:
    return str(uuid.uuid4())


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS roles (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS permissions (
    id TEXT PRIMARY KEY,
    role_id TEXT NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    UNIQUE(role_id, code)
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role_id TEXT REFERENCES roles(id),
    role_name TEXT NOT NULL DEFAULT 'Sales User',
    is_active INTEGER NOT NULL DEFAULT 1,
    last_login_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS companies (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    normalized_domain TEXT UNIQUE NOT NULL,
    industry TEXT NOT NULL DEFAULT 'Unknown',
    geography TEXT NOT NULL DEFAULT 'Unknown',
    employee_range TEXT NOT NULL DEFAULT 'Unknown',
    description TEXT NOT NULL DEFAULT '',
    tech_stack_json TEXT NOT NULL DEFAULT '[]',
    enrichment_status TEXT NOT NULL DEFAULT 'pending',
    provenance_json TEXT NOT NULL DEFAULT '{}',
    is_demo INTEGER NOT NULL DEFAULT 0,
    hubspot_company_id TEXT,
    owner_user_id TEXT REFERENCES users(id),
    last_enriched_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS company_domains (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    domain TEXT UNIQUE NOT NULL,
    is_primary INTEGER NOT NULL DEFAULT 1,
    dns_verified INTEGER NOT NULL DEFAULT 0,
    https_verified INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS source_registry (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    adapter_type TEXT NOT NULL,
    base_url TEXT NOT NULL DEFAULT '',
    credibility_weight REAL NOT NULL DEFAULT 0.8,
    rate_limit_rpm INTEGER NOT NULL DEFAULT 30,
    is_enabled INTEGER NOT NULL DEFAULT 1,
    config_json TEXT NOT NULL DEFAULT '{}',
    last_checked_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS company_sources (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    source_id TEXT REFERENCES source_registry(id),
    source_name TEXT NOT NULL,
    source_url TEXT NOT NULL DEFAULT '',
    discovered_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS contacts (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    job_title TEXT NOT NULL DEFAULT 'Unknown',
    department TEXT NOT NULL DEFAULT 'Unknown',
    seniority TEXT NOT NULL DEFAULT 'Unknown',
    email TEXT,
    profile_url TEXT,
    data_source TEXT NOT NULL DEFAULT 'manual',
    verification_status TEXT NOT NULL DEFAULT 'public_professional',
    buying_committee_role TEXT NOT NULL DEFAULT 'Unknown',
    is_demo INTEGER NOT NULL DEFAULT 0,
    last_verified_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS buying_committees (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    contact_id TEXT NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    role_type TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 0.5,
    rationale TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(company_id, contact_id, role_type)
);

CREATE TABLE IF NOT EXISTS evidence_documents (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    source_url TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    content_hash TEXT NOT NULL,
    excerpt TEXT NOT NULL,
    raw_text TEXT NOT NULL DEFAULT '',
    source_credibility REAL NOT NULL DEFAULT 0.7,
    is_demo INTEGER NOT NULL DEFAULT 0,
    collected_at TEXT NOT NULL,
    UNIQUE(company_id, content_hash)
);

CREATE TABLE IF NOT EXISTS signal_observations (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    evidence_id TEXT NOT NULL REFERENCES evidence_documents(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    source_url TEXT NOT NULL,
    evidence_excerpt TEXT NOT NULL,
    detection_method TEXT NOT NULL DEFAULT 'deterministic_rule',
    confidence REAL NOT NULL,
    source_credibility REAL NOT NULL DEFAULT 0.7,
    classification_rationale TEXT NOT NULL,
    verification_status TEXT NOT NULL DEFAULT 'UNKNOWN',
    dedupe_key TEXT UNIQUE NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    first_observed_at TEXT NOT NULL,
    last_observed_at TEXT NOT NULL,
    expires_at TEXT
);

CREATE TABLE IF NOT EXISTS account_scores (
    id TEXT PRIMARY KEY,
    company_id TEXT UNIQUE NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    gtm_intent_score REAL NOT NULL DEFAULT 0.0,
    confidence_score REAL NOT NULL DEFAULT 0.0,
    signal_freshness_score REAL NOT NULL DEFAULT 0.0,
    data_quality_score REAL NOT NULL DEFAULT 0.0,
    priority_tier TEXT NOT NULL DEFAULT 'Insufficient Data',
    explanation_json TEXT NOT NULL DEFAULT '{}',
    scored_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS score_history (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    gtm_intent_score REAL NOT NULL,
    priority_tier TEXT NOT NULL,
    explanation_json TEXT NOT NULL DEFAULT '{}',
    recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sales_recommendations (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    recommended_action TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'medium',
    outreach_draft TEXT NOT NULL DEFAULT '',
    meeting_prep TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending_approval',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lead_records (
    id TEXT PRIMARY KEY,
    company_id TEXT REFERENCES companies(id),
    email TEXT NOT NULL,
    full_name TEXT NOT NULL DEFAULT '',
    company_name TEXT NOT NULL DEFAULT '',
    domain TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'webhook',
    qualification_status TEXT NOT NULL DEFAULT 'new',
    assigned_owner TEXT,
    lead_score REAL NOT NULL DEFAULT 0.0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS routing_rules (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    min_gtm_score REAL NOT NULL DEFAULT 70.0,
    require_qualifying_signal INTEGER NOT NULL DEFAULT 1,
    assign_owner_email TEXT NOT NULL,
    notify_slack INTEGER NOT NULL DEFAULT 1,
    prepare_crm_sync INTEGER NOT NULL DEFAULT 1,
    is_enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_research_briefs (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    provider TEXT NOT NULL DEFAULT 'ollama',
    model_name TEXT NOT NULL DEFAULT 'qwen2.5:3b',
    summary TEXT NOT NULL,
    facts_json TEXT NOT NULL DEFAULT '[]',
    inferences_json TEXT NOT NULL DEFAULT '[]',
    unknowns_json TEXT NOT NULL DEFAULT '[]',
    evidence_ids_json TEXT NOT NULL DEFAULT '[]',
    recommended_next_action TEXT NOT NULL DEFAULT '',
    confidence REAL NOT NULL DEFAULT 0.0,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS crm_sync_records (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    provider TEXT NOT NULL DEFAULT 'hubspot',
    external_id TEXT,
    idempotency_key TEXT UNIQUE NOT NULL,
    dry_run INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'pending',
    payload_json TEXT NOT NULL DEFAULT '{}',
    response_json TEXT NOT NULL DEFAULT '{}',
    error_message TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0,
    synced_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alert_records (
    id TEXT PRIMARY KEY,
    company_id TEXT REFERENCES companies(id) ON DELETE SET NULL,
    channel TEXT NOT NULL DEFAULT 'slack',
    alert_type TEXT NOT NULL,
    dedupe_key TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'sent',
    message_preview TEXT NOT NULL DEFAULT '',
    error_message TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS integration_configs (
    id TEXT PRIMARY KEY,
    provider TEXT UNIQUE NOT NULL,
    is_enabled INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'disconnected',
    encrypted_secret TEXT NOT NULL DEFAULT '',
    config_json TEXT NOT NULL DEFAULT '{}',
    last_tested_at TEXT,
    last_error TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS approval_records (
    id TEXT PRIMARY KEY,
    company_id TEXT REFERENCES companies(id) ON DELETE CASCADE,
    action_type TEXT NOT NULL,
    proposed_payload_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'pending',
    requested_by TEXT NOT NULL DEFAULT 'system',
    decided_by TEXT,
    decision_notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    decided_at TEXT
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id TEXT PRIMARY KEY,
    correlation_id TEXT NOT NULL,
    trigger_type TEXT NOT NULL DEFAULT 'manual',
    status TEXT NOT NULL DEFAULT 'running',
    lock_key TEXT,
    summary_json TEXT NOT NULL DEFAULT '{}',
    started_at TEXT NOT NULL,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS pipeline_stages (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES pipeline_runs(id) ON DELETE CASCADE,
    stage_name TEXT NOT NULL,
    stage_order INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    input_summary TEXT NOT NULL DEFAULT '',
    output_summary TEXT NOT NULL DEFAULT '',
    error_message TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    started_at TEXT,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS scheduled_jobs (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    job_type TEXT NOT NULL DEFAULT 'full_gtm_pipeline',
    interval_minutes INTEGER NOT NULL DEFAULT 360,
    is_paused INTEGER NOT NULL DEFAULT 0,
    last_run_at TEXT,
    next_run_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS system_logs (
    id TEXT PRIMARY KEY,
    level TEXT NOT NULL,
    module TEXT NOT NULL,
    error_code TEXT,
    correlation_id TEXT NOT NULL DEFAULT '-',
    pipeline_run_id TEXT,
    stage TEXT,
    message TEXT NOT NULL,
    stack_trace TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    actor_email TEXT NOT NULL,
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT NOT NULL DEFAULT '',
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS diagnostic_events (
    id TEXT PRIMARY KEY,
    component TEXT NOT NULL,
    severity TEXT NOT NULL,
    what_failed TEXT NOT NULL,
    where_failed TEXT NOT NULL,
    why_failed TEXT NOT NULL,
    evidence_text TEXT NOT NULL DEFAULT '',
    recommended_action TEXT NOT NULL,
    safe_to_retry INTEGER NOT NULL DEFAULT 1,
    resolved INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_companies_domain ON companies(normalized_domain);
CREATE INDEX IF NOT EXISTS idx_signals_company_cat ON signal_observations(company_id, category);
CREATE INDEX IF NOT EXISTS idx_scores_tier ON account_scores(priority_tier);
CREATE INDEX IF NOT EXISTS idx_logs_created ON system_logs(created_at);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at);
"""


class SQLiteStore:
    def __init__(self, db_path: Optional[str] = None) -> None:
        if db_path is None:
            url = get_settings().database_url
            if url.startswith("sqlite:///"):
                db_path = url.replace("sqlite:///", "", 1)
            else:
                db_path = str(Path(__file__).resolve().parents[2] / "data" / "complianceradar.db")
        self.db_path = db_path
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._shared_mem_conn: Optional[sqlite3.Connection] = None
        if self.db_path == ":memory:":
            self._shared_mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._shared_mem_conn.row_factory = sqlite3.Row
        self.init_schema()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            if self._shared_mem_conn is not None:
                conn = self._shared_mem_conn
                conn.execute("PRAGMA foreign_keys = ON;")
                try:
                    yield conn
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise
            else:
                conn = sqlite3.connect(self.db_path, timeout=30.0, check_same_thread=False)
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys = ON;")
                try:
                    yield conn
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise
                finally:
                    conn.close()

    def init_schema(self) -> None:
        with self.connection() as conn:
            conn.executescript(SCHEMA_SQL)
        self._seed_defaults()

    def _seed_defaults(self) -> None:
        from app.core.security import ROLE_PERMISSIONS

        now = utcnow_iso()
        with self.connection() as conn:
            for role_name, perms in ROLE_PERMISSIONS.items():
                row = conn.execute("SELECT id FROM roles WHERE name = ?", (role_name,)).fetchone()
                if not row:
                    role_id = new_uuid_str()
                    conn.execute(
                        "INSERT INTO roles (id, name, description, created_at) VALUES (?, ?, ?, ?)",
                        (role_id, role_name, f"{role_name} role", now),
                    )
                else:
                    role_id = row["id"]
                for code in perms:
                    conn.execute(
                        "INSERT OR IGNORE INTO permissions (id, role_id, code) VALUES (?, ?, ?)",
                        (new_uuid_str(), role_id, code),
                    )

            # Seed default integration config placeholders
            default_integrations = [
                ("ollama", {"base_url": get_settings().ollama_base_url, "model": get_settings().ollama_model}),
                ("anthropic", {"model": get_settings().anthropic_model}),
                ("hubspot", {"base_url": get_settings().hubspot_base_url, "dry_run": True}),
                ("slack", {"hot_threshold": 75, "cooldown_minutes": 60}),
                ("scoring_weights", {
                    "security_hiring": 25,
                    "vendor_evaluation": 25,
                    "compliance_initiative": 20,
                    "funding_growth": 15,
                    "market_expansion": 10,
                    "security_incident": 5,
                    "hot_threshold": 75,
                    "warm_threshold": 45,
                }),
                ("company_profile", {"company_name": "", "setup_completed": False}),
            ]
            for provider, cfg in default_integrations:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO integration_configs
                    (id, provider, is_enabled, status, encrypted_secret, config_json, updated_at)
                    VALUES (?, ?, 0, 'disconnected', '', ?, ?)
                    """,
                    (new_uuid_str(), provider, json.dumps(cfg), now),
                )

            # Seed default public source registry adapters
            default_sources = [
                ("Company Website & Security Page", "website", "", 0.85, 20),
                ("Public Careers & Job Listings", "careers", "", 0.90, 15),
                ("SEC EDGAR Public Filings", "sec_edgar", "https://data.sec.gov", 0.95, 10),
                ("Public Press & Funding Announcements", "news_rss", "", 0.80, 20),
                ("Public Procurement & RFPs", "procurement", "", 0.92, 15),
            ]
            for name, adapter_type, base_url, weight, rpm in default_sources:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO source_registry
                    (id, name, adapter_type, base_url, credibility_weight, rate_limit_rpm, is_enabled, config_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 1, '{}', ?)
                    """,
                    (new_uuid_str(), name, adapter_type, base_url, weight, rpm, now),
                )

    def query_all(self, sql: str, params: Tuple[Any, ...] = ()) -> List[Dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def query_one(self, sql: str, params: Tuple[Any, ...] = ()) -> Optional[Dict[str, Any]]:
        with self.connection() as conn:
            row = conn.execute(sql, params).fetchone()
            return dict(row) if row else None

    def execute(self, sql: str, params: Tuple[Any, ...] = ()) -> int:
        with self.connection() as conn:
            cur = conn.execute(sql, params)
            return cur.rowcount

    def table_count(self) -> int:
        rows = self.query_all("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        return len(rows)

    def add_audit_log(
        self,
        actor_email: str,
        action: str,
        resource_type: str,
        resource_id: str = "",
        details: Optional[Dict[str, Any]] = None,
    ) -> str:
        log_id = new_uuid_str()
        self.execute(
            """
            INSERT INTO audit_logs (id, actor_email, action, resource_type, resource_id, details_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (log_id, actor_email, action, resource_type, resource_id, json.dumps(details or {}), utcnow_iso()),
        )
        return log_id

    def add_system_log(
        self,
        level: str,
        module: str,
        message: str,
        *,
        error_code: Optional[str] = None,
        correlation_id: str = "-",
        pipeline_run_id: Optional[str] = None,
        stage: Optional[str] = None,
        stack_trace: Optional[str] = None,
    ) -> str:
        from app.core.security import redact_secrets

        log_id = new_uuid_str()
        self.execute(
            """
            INSERT INTO system_logs
            (id, level, module, error_code, correlation_id, pipeline_run_id, stage, message, stack_trace, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                log_id,
                level.upper(),
                module,
                error_code,
                correlation_id,
                pipeline_run_id,
                stage,
                redact_secrets(message),
                redact_secrets(stack_trace) if stack_trace else None,
                utcnow_iso(),
            ),
        )
        return log_id


_DEFAULT_STORE: Optional[SQLiteStore] = None


def get_store() -> SQLiteStore:
    global _DEFAULT_STORE
    if _DEFAULT_STORE is None:
        _DEFAULT_STORE = SQLiteStore()
    return _DEFAULT_STORE


def set_store(store: SQLiteStore) -> None:
    global _DEFAULT_STORE
    _DEFAULT_STORE = store
