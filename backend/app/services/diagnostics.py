from __future__ import annotations

import json
import os
import shutil
import socket
from typing import Any, Dict, List
from urllib.parse import urlparse

from app.core.config import get_settings
from app.core.logging_config import get_ai_debug_events, get_api_debug_events, get_recent_logs
from app.core.security import redact_secrets
from app.db.sqlite_store import SQLiteStore, utcnow_iso


def _check_tcp(url: str, default_port: int) -> bool:
    try:
        parsed = urlparse(url)
        host = parsed.hostname or "localhost"
        port = parsed.port or default_port
        with socket.create_connection((host, port), timeout=1.0):
            return True
    except Exception:
        return False


def get_system_health(store: SQLiteStore) -> Dict[str, Any]:
    settings = get_settings()
    disk = shutil.disk_usage(".")
    disk_free_gb = round(disk.free / (1024 ** 3), 2)
    disk_total_gb = round(disk.total / (1024 ** 3), 2)

    db_ok = True
    table_count = 0
    try:
        table_count = store.table_count()
    except Exception:
        db_ok = False

    valkey_ok = _check_tcp(settings.valkey_url, 6379)
    ollama_ok = _check_tcp(settings.ollama_base_url, 11434)

    integrations = store.query_all("SELECT provider, is_enabled, status, last_tested_at, last_error FROM integration_configs")
    int_map = {i["provider"]: i for i in integrations}

    cpu_load = None
    try:
        cpu_load = os.getloadavg()[0]
    except (AttributeError, OSError):
        cpu_load = None

    return {
        "status": "healthy" if db_ok else "degraded",
        "version": settings.app_version,
        "checked_at": utcnow_iso(),
        "components": {
            "backend": {"status": "healthy"},
            "database": {"status": "healthy" if db_ok else "down", "engine": "sqlite" if settings.database_url.startswith("sqlite") else "postgresql", "tables": table_count},
            "valkey": {"status": "healthy" if valkey_ok else "offline", "note": "Local queue falls back to DB persistence when Valkey is offline"},
            "ollama": {"status": "healthy" if ollama_ok else "offline", "model": settings.ollama_model},
            "hubspot": int_map.get("hubspot", {"status": "disconnected"}),
            "slack": int_map.get("slack", {"status": "disconnected"}),
        },
        "resources": {
            "disk_free_gb": disk_free_gb,
            "disk_total_gb": disk_total_gb,
            "cpu_load_1m": cpu_load,
        },
    }


def get_root_cause_analyses(store: SQLiteStore) -> List[Dict[str, Any]]:
    events = store.query_all("SELECT * FROM diagnostic_events ORDER BY created_at DESC LIMIT 50")
    if events:
        return events

    # Also synthesize root-cause guidance for any failed CRM syncs or alerts
    failed_syncs = store.query_all("SELECT * FROM crm_sync_records WHERE status = 'failed' ORDER BY synced_at DESC LIMIT 10")
    out: List[Dict[str, Any]] = []
    for fs in failed_syncs:
        out.append({
            "id": fs["id"],
            "component": "hubspot_crm",
            "severity": "medium",
            "what_failed": "HubSpot company synchronization failed",
            "where_failed": f"crm_sync_records/{fs['id']}",
            "why_failed": fs.get("error_message") or "Unknown API error",
            "evidence_text": f"Idempotency key: {fs['idempotency_key'][:16]}...",
            "recommended_action": "Verify HUBSPOT_SERVICE_KEY and custom property names in Settings > HubSpot, then retry sync.",
            "safe_to_retry": True,
            "resolved": False,
            "created_at": fs["synced_at"],
        })
    return out


def build_sanitized_diagnostic_report(store: SQLiteStore) -> Dict[str, Any]:
    health = get_system_health(store)
    recent_errors = store.query_all(
        "SELECT id, level, module, error_code, correlation_id, pipeline_run_id, stage, message, created_at "
        "FROM system_logs WHERE level IN ('ERROR', 'CRITICAL', 'WARNING') ORDER BY created_at DESC LIMIT 50"
    )
    failed_runs = store.query_all(
        "SELECT id, correlation_id, trigger_type, status, started_at, finished_at FROM pipeline_runs WHERE status = 'failed' ORDER BY started_at DESC LIMIT 20"
    )
    report = {
        "generated_at": utcnow_iso(),
        "application_version": get_settings().app_version,
        "system_health": health,
        "recent_errors": recent_errors,
        "failed_pipeline_runs": failed_runs,
        "api_debug_events": get_api_debug_events(30),
        "ai_debug_events": get_ai_debug_events(30),
        "in_memory_logs": get_recent_logs(limit=50),
        "root_cause_analyses": get_root_cause_analyses(store),
    }
    # Final defense-in-depth redaction pass
    sanitized_str = redact_secrets(json.dumps(report, default=str))
    return json.loads(sanitized_str)
