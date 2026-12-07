from __future__ import annotations

import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import get_db, require_permission
from app.core.security import decrypt_secret, encrypt_secret, mask_secret
from app.db.sqlite_store import SQLiteStore, utcnow_iso
from app.services.hubspot import sync_company_to_hubspot, test_hubspot_connection
from app.services.slack import send_slack_message

router = APIRouter(prefix="/api/integrations", tags=["integrations"])


class UpdateIntegrationRequest(BaseModel):
    is_enabled: Optional[bool] = None
    secret: Optional[str] = None
    clear_secret: bool = False
    config: Optional[Dict[str, Any]] = None


class SlackTestRequest(BaseModel):
    message: str = "ComplianceRadar test alert: Slack webhook connection verified."


class ToggleSourceRequest(BaseModel):
    is_enabled: bool


@router.get("")
def list_integrations(
    _user: dict = Depends(require_permission("integrations:read")),
    store: SQLiteStore = Depends(get_db),
):
    rows = store.query_all("SELECT id, provider, is_enabled, status, encrypted_secret, config_json, last_tested_at, last_error, updated_at FROM integration_configs")
    out = []
    for r in rows:
        has_secret = bool(r.get("encrypted_secret"))
        masked = ""
        if has_secret:
            try:
                masked = mask_secret(decrypt_secret(r["encrypted_secret"]))
            except Exception:
                masked = "****"
        out.append({
            "id": r["id"],
            "provider": r["provider"],
            "is_enabled": bool(r["is_enabled"]),
            "status": r["status"],
            "has_secret": has_secret,
            "masked_secret": masked,
            "config": json.loads(r["config_json"] or "{}"),
            "last_tested_at": r["last_tested_at"],
            "last_error": r["last_error"],
            "updated_at": r["updated_at"],
        })
    return {"items": out}


@router.put("/{provider}")
def update_integration(
    provider: str,
    body: UpdateIntegrationRequest,
    actor: dict = Depends(require_permission("integrations:configure")),
    store: SQLiteStore = Depends(get_db),
):
    row = store.query_one("SELECT * FROM integration_configs WHERE provider = ?", (provider,))
    if not row:
        raise HTTPException(status_code=404, detail=f"Integration '{provider}' not found.")

    enc = row["encrypted_secret"]
    if body.clear_secret:
        enc = ""
    elif body.secret is not None and body.secret.strip() != "":
        enc = encrypt_secret(body.secret.strip())

    cfg = json.loads(row["config_json"] or "{}")
    if body.config:
        cfg.update(body.config)

    is_enabled = int(body.is_enabled) if body.is_enabled is not None else row["is_enabled"]
    status_val = "configured" if (enc or provider in ("ollama", "scoring_weights", "company_profile")) and is_enabled else row["status"]
    if body.clear_secret:
        status_val = "disconnected"

    store.execute(
        "UPDATE integration_configs SET is_enabled = ?, status = ?, encrypted_secret = ?, config_json = ?, updated_at = ? WHERE provider = ?",
        (is_enabled, status_val, enc, json.dumps(cfg), utcnow_iso(), provider),
    )
    store.add_audit_log(actor["email"], "update_integration", "integration", provider, {"is_enabled": bool(is_enabled)})
    return {"provider": provider, "is_enabled": bool(is_enabled), "status": status_val, "has_secret": bool(enc)}


@router.post("/hubspot/test")
def hubspot_test(
    _user: dict = Depends(require_permission("integrations:read")),
    store: SQLiteStore = Depends(get_db),
):
    return test_hubspot_connection(store)


@router.post("/hubspot/sync/{company_id}")
def hubspot_sync_company(
    company_id: str,
    dry_run: Optional[bool] = None,
    actor: dict = Depends(require_permission("integrations:sync")),
    store: SQLiteStore = Depends(get_db),
):
    try:
        res = sync_company_to_hubspot(store, company_id, dry_run=dry_run)
        store.add_audit_log(actor["email"], "hubspot_sync", "company", company_id, {"status": res["status"]})
        return res
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/hubspot/history")
def hubspot_history(
    _user: dict = Depends(require_permission("integrations:read")),
    store: SQLiteStore = Depends(get_db),
):
    rows = store.query_all(
        """
        SELECT r.*, c.name AS company_name, c.normalized_domain
        FROM crm_sync_records r
        JOIN companies c ON r.company_id = c.id
        ORDER BY r.synced_at DESC LIMIT 100
        """
    )
    return {"items": rows}


@router.post("/slack/test")
def slack_test(
    body: SlackTestRequest,
    actor: dict = Depends(require_permission("integrations:sync")),
    store: SQLiteStore = Depends(get_db),
):
    res = send_slack_message(store, text=body.message, alert_type="manual_test")
    store.add_audit_log(actor["email"], "slack_test", "integration", "slack", res)
    return res


@router.get("/slack/history")
def slack_history(
    _user: dict = Depends(require_permission("integrations:read")),
    store: SQLiteStore = Depends(get_db),
):
    rows = store.query_all("SELECT * FROM alert_records ORDER BY created_at DESC LIMIT 100")
    return {"items": rows}


@router.get("/sources")
def list_data_sources(
    _user: dict = Depends(require_permission("integrations:read")),
    store: SQLiteStore = Depends(get_db),
):
    return {"items": store.query_all("SELECT * FROM source_registry ORDER BY name ASC")}


@router.patch("/sources/{source_id}")
def toggle_data_source(
    source_id: str,
    body: ToggleSourceRequest,
    actor: dict = Depends(require_permission("integrations:configure")),
    store: SQLiteStore = Depends(get_db),
):
    updated = store.execute(
        "UPDATE source_registry SET is_enabled = ? WHERE id = ?",
        (1 if body.is_enabled else 0, source_id),
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Data source not found.")
    store.add_audit_log(actor["email"], "toggle_source", "source_registry", source_id, {"is_enabled": body.is_enabled})
    return store.query_one("SELECT * FROM source_registry WHERE id = ?", (source_id,))
