from __future__ import annotations

import json
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import get_db, require_permission
from app.db.sqlite_store import SQLiteStore, utcnow_iso
from app.services.backup import create_backup, export_all_data, list_backups, restore_backup
from app.services.demo_seed import reset_demo_data, seed_demo_data

router = APIRouter(prefix="/api/settings", tags=["settings"])


class CompanyProfileRequest(BaseModel):
    company_name: str
    domain: str = ""
    target_icp: str = "B2B SaaS & Enterprise"
    setup_completed: bool = True


class RestoreRequest(BaseModel):
    filename: str


@router.get("/company-profile")
def get_company_profile(
    _user: dict = Depends(require_permission("settings:read")),
    store: SQLiteStore = Depends(get_db),
):
    row = store.query_one("SELECT config_json FROM integration_configs WHERE provider = 'company_profile'")
    return json.loads(row["config_json"]) if row else {}


@router.put("/company-profile")
def update_company_profile(
    body: CompanyProfileRequest,
    actor: dict = Depends(require_permission("settings:write")),
    store: SQLiteStore = Depends(get_db),
):
    payload = {
        "company_name": body.company_name.strip(),
        "domain": body.domain.strip(),
        "target_icp": body.target_icp.strip(),
        "setup_completed": body.setup_completed,
    }
    store.execute(
        "UPDATE integration_configs SET config_json = ?, status = 'configured', updated_at = ? WHERE provider = 'company_profile'",
        (json.dumps(payload), utcnow_iso()),
    )
    store.add_audit_log(actor["email"], "update_company_profile", "settings", "company_profile")
    return payload


@router.get("/audit-logs")
def list_audit_logs(
    _user: dict = Depends(require_permission("audit:read")),
    store: SQLiteStore = Depends(get_db),
):
    rows = store.query_all("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 250")
    return {"items": rows}


@router.post("/backup")
def run_backup(
    actor: dict = Depends(require_permission("backup:execute")),
    store: SQLiteStore = Depends(get_db),
):
    res = create_backup(store)
    store.add_audit_log(actor["email"], "create_backup", "backup", res["filename"])
    return res


@router.get("/backups")
def get_backups(_user: dict = Depends(require_permission("backup:read"))):
    return {"items": list_backups()}


@router.post("/restore")
def run_restore(
    body: RestoreRequest,
    actor: dict = Depends(require_permission("backup:execute")),
    store: SQLiteStore = Depends(get_db),
):
    try:
        res = restore_backup(store, body.filename)
        store.add_audit_log(actor["email"], "restore_backup", "backup", body.filename)
        return res
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/export")
def export_data(
    actor: dict = Depends(require_permission("backup:read")),
    store: SQLiteStore = Depends(get_db),
):
    store.add_audit_log(actor["email"], "export_data", "export", "")
    return export_all_data(store)


@router.post("/demo/seed")
def seed_demo(
    actor: dict = Depends(require_permission("accounts:write")),
    store: SQLiteStore = Depends(get_db),
):
    res = seed_demo_data(store)
    store.add_audit_log(actor["email"], "seed_demo_data", "demo", "")
    return res


@router.post("/demo/reset")
def reset_demo(
    actor: dict = Depends(require_permission("accounts:delete")),
    store: SQLiteStore = Depends(get_db),
):
    res = reset_demo_data(store)
    store.add_audit_log(actor["email"], "reset_demo_data", "demo", "")
    return res
