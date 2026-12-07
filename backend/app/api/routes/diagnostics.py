from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_db, require_permission
from app.core.logging_config import get_ai_debug_events, get_api_debug_events, get_recent_logs
from app.core.security import has_permission
from app.db.sqlite_store import SQLiteStore
from app.services.diagnostics import build_sanitized_diagnostic_report, get_root_cause_analyses, get_system_health

router = APIRouter(prefix="/api/diagnostics", tags=["diagnostics"])


@router.get("/health")
def health_check(store: SQLiteStore = Depends(get_db)):
    return get_system_health(store)


@router.get("/logs")
def read_logs(
    level: Optional[str] = Query(default=None),
    module: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: dict = Depends(require_permission("diagnostics:read")),
    store: SQLiteStore = Depends(get_db),
):
    include_stack = has_permission(user["role_name"], "diagnostics:stacktrace")
    sql = "SELECT id, level, module, error_code, correlation_id, pipeline_run_id, stage, message, created_at"
    if include_stack:
        sql += ", stack_trace"
    sql += " FROM system_logs WHERE 1=1"
    params: list = []
    if level:
        sql += " AND level = ?"
        params.append(level.upper())
    if module:
        sql += " AND LOWER(module) LIKE ?"
        params.append(f"%{module.lower()}%")
    if search:
        sql += " AND LOWER(message) LIKE ?"
        params.append(f"%{search.lower()}%")
    sql += " ORDER BY created_at DESC LIMIT 200"

    db_logs = store.query_all(sql, tuple(params))
    mem_logs = get_recent_logs(level=level, module=module, search=search, limit=100)
    return {"db_logs": db_logs, "stream_logs": mem_logs}


@router.get("/api-events")
def api_events(_user: dict = Depends(require_permission("diagnostics:read"))):
    return {"items": get_api_debug_events(100)}


@router.get("/ai-events")
def ai_events(_user: dict = Depends(require_permission("diagnostics:read"))):
    return {"items": get_ai_debug_events(100)}


@router.get("/root-cause")
def root_cause(
    _user: dict = Depends(require_permission("diagnostics:read")),
    store: SQLiteStore = Depends(get_db),
):
    return {"items": get_root_cause_analyses(store)}


@router.get("/report")
def export_diagnostic_report(
    actor: dict = Depends(require_permission("diagnostics:export")),
    store: SQLiteStore = Depends(get_db),
):
    report = build_sanitized_diagnostic_report(store)
    store.add_audit_log(actor["email"], "export_diagnostic_report", "diagnostics", "")
    return report
