from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.deps import get_db, require_permission
from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso
from app.services.hubspot import sync_company_to_hubspot
from app.services.routing import ingest_inbound_lead

router = APIRouter(prefix="/api", tags=["leads"])


class InboundLeadRequest(BaseModel):
    email: str = Field(..., min_length=5)
    full_name: str = ""
    company_name: str = ""
    domain: str = ""
    source: str = "webhook"
    notes: str = ""


class CreateRoutingRuleRequest(BaseModel):
    name: str = Field(..., min_length=2)
    min_gtm_score: float = 70.0
    require_qualifying_signal: bool = True
    assign_owner_email: str = Field(..., min_length=5)
    notify_slack: bool = True
    prepare_crm_sync: bool = True


class ApprovalDecisionRequest(BaseModel):
    decision: str  # approved, rejected
    notes: str = ""


@router.get("/leads")
def list_leads(
    _user: dict = Depends(require_permission("leads:read")),
    store: SQLiteStore = Depends(get_db),
):
    rows = store.query_all("SELECT * FROM lead_records ORDER BY created_at DESC LIMIT 200")
    return {"items": rows}


@router.post("/leads/webhook")
def inbound_lead_webhook(
    body: InboundLeadRequest,
    store: SQLiteStore = Depends(get_db),
):
    lead = ingest_inbound_lead(
        store,
        email=body.email,
        full_name=body.full_name,
        company_name=body.company_name,
        domain=body.domain,
        source=body.source,
        notes=body.notes,
    )
    return lead


@router.get("/routing-rules")
def list_routing_rules(
    _user: dict = Depends(require_permission("leads:read")),
    store: SQLiteStore = Depends(get_db),
):
    return {"items": store.query_all("SELECT * FROM routing_rules ORDER BY created_at DESC")}


@router.post("/routing-rules")
def create_routing_rule(
    body: CreateRoutingRuleRequest,
    actor: dict = Depends(require_permission("leads:write")),
    store: SQLiteStore = Depends(get_db),
):
    rid = new_uuid_str()
    store.execute(
        """
        INSERT INTO routing_rules
        (id, name, min_gtm_score, require_qualifying_signal, assign_owner_email, notify_slack, prepare_crm_sync, is_enabled, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (rid, body.name.strip(), body.min_gtm_score, int(body.require_qualifying_signal), body.assign_owner_email.strip(), int(body.notify_slack), int(body.prepare_crm_sync), utcnow_iso()),
    )
    store.add_audit_log(actor["email"], "create_routing_rule", "routing_rule", rid)
    return store.query_one("SELECT * FROM routing_rules WHERE id = ?", (rid,))


@router.get("/approvals")
def list_approvals(
    _user: dict = Depends(require_permission("leads:read")),
    store: SQLiteStore = Depends(get_db),
):
    rows = store.query_all(
        """
        SELECT a.*, c.name AS company_name, c.normalized_domain
        FROM approval_records a
        LEFT JOIN companies c ON a.company_id = c.id
        ORDER BY a.created_at DESC LIMIT 100
        """
    )
    return {"items": rows}


@router.post("/approvals/{approval_id}/decide")
def decide_approval(
    approval_id: str,
    body: ApprovalDecisionRequest,
    actor: dict = Depends(require_permission("leads:approve")),
    store: SQLiteStore = Depends(get_db),
):
    decision = body.decision.lower()
    if decision not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="Decision must be 'approved' or 'rejected'.")
    rec = store.query_one("SELECT * FROM approval_records WHERE id = ?", (approval_id,))
    if not rec:
        raise HTTPException(status_code=404, detail="Approval record not found.")

    store.execute(
        "UPDATE approval_records SET status = ?, decided_by = ?, decision_notes = ?, decided_at = ? WHERE id = ?",
        (decision, actor["email"], body.notes, utcnow_iso(), approval_id),
    )
    sync_result = None
    if decision == "approved" and rec["action_type"] == "hubspot_crm_sync" and rec["company_id"]:
        sync_result = sync_company_to_hubspot(store, rec["company_id"])

    store.add_audit_log(actor["email"], f"approval_{decision}", "approval", approval_id)
    return {"status": decision, "crm_sync": sync_result}
