from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.deps import get_db, require_permission
from app.db.sqlite_store import SQLiteStore
from app.services.discovery import add_evidence_document
from app.services.scoring_engine import score_company
from app.services.signal_engine import SIGNAL_CATEGORIES, detect_and_store_signals_for_evidence

router = APIRouter(prefix="/api", tags=["signals"])


class AddEvidenceRequest(BaseModel):
    company_id: str
    source_url: str = Field(..., min_length=8)
    title: str = "Public Document"
    text: str = Field(..., min_length=5)
    source_credibility: float = 0.8


class VerifySignalRequest(BaseModel):
    verification_status: str  # TRUE, FALSE, UNKNOWN
    rationale: Optional[str] = None


@router.get("/signals")
def list_signals(
    category: Optional[str] = Query(default=None),
    verification_status: Optional[str] = Query(default=None),
    company_id: Optional[str] = Query(default=None),
    _user: dict = Depends(require_permission("signals:read")),
    store: SQLiteStore = Depends(get_db),
):
    sql = """
        SELECT s.*, c.name AS company_name, c.normalized_domain
        FROM signal_observations s
        JOIN companies c ON s.company_id = c.id
        WHERE 1=1
    """
    params: list = []
    if category:
        sql += " AND s.category = ?"
        params.append(category)
    if verification_status:
        sql += " AND s.verification_status = ?"
        params.append(verification_status.upper())
    if company_id:
        sql += " AND s.company_id = ?"
        params.append(company_id)
    sql += " ORDER BY s.last_observed_at DESC LIMIT 250"
    return {"items": store.query_all(sql, tuple(params)), "categories": SIGNAL_CATEGORIES}


@router.patch("/signals/{signal_id}/verify")
def verify_signal(
    signal_id: str,
    body: VerifySignalRequest,
    actor: dict = Depends(require_permission("signals:verify")),
    store: SQLiteStore = Depends(get_db),
):
    status_val = body.verification_status.upper()
    if status_val not in ("TRUE", "FALSE", "UNKNOWN"):
        raise HTTPException(status_code=400, detail="verification_status must be TRUE, FALSE, or UNKNOWN.")
    sig = store.query_one("SELECT * FROM signal_observations WHERE id = ?", (signal_id,))
    if not sig:
        raise HTTPException(status_code=404, detail="Signal not found.")
    rationale = body.rationale or sig["classification_rationale"]
    store.execute(
        "UPDATE signal_observations SET verification_status = ?, classification_rationale = ? WHERE id = ?",
        (status_val, rationale, signal_id),
    )
    score_company(store, sig["company_id"])
    store.add_audit_log(actor["email"], "verify_signal", "signal", signal_id, {"status": status_val})
    return store.query_one("SELECT * FROM signal_observations WHERE id = ?", (signal_id,))


@router.get("/evidence")
def list_evidence(
    company_id: Optional[str] = Query(default=None),
    _user: dict = Depends(require_permission("signals:read")),
    store: SQLiteStore = Depends(get_db),
):
    if company_id:
        rows = store.query_all(
            "SELECT e.*, c.name AS company_name FROM evidence_documents e JOIN companies c ON e.company_id = c.id WHERE e.company_id = ? ORDER BY e.collected_at DESC",
            (company_id,),
        )
    else:
        rows = store.query_all(
            "SELECT e.*, c.name AS company_name FROM evidence_documents e JOIN companies c ON e.company_id = c.id ORDER BY e.collected_at DESC LIMIT 200"
        )
    return {"items": rows}


@router.post("/evidence")
def add_evidence_and_detect(
    body: AddEvidenceRequest,
    actor: dict = Depends(require_permission("signals:write")),
    store: SQLiteStore = Depends(get_db),
):
    comp = store.query_one("SELECT id, is_demo FROM companies WHERE id = ?", (body.company_id,))
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found.")
    doc = add_evidence_document(
        store,
        company_id=body.company_id,
        source_url=body.source_url,
        title=body.title,
        text=body.text,
        source_credibility=body.source_credibility,
        is_demo=bool(comp.get("is_demo")),
    )
    sigs = detect_and_store_signals_for_evidence(store, company_id=body.company_id, evidence_id=doc["id"])
    new_score = score_company(store, body.company_id)
    store.add_audit_log(actor["email"], "add_evidence", "evidence", doc["id"], {"signals_detected": len(sigs)})
    return {"evidence": doc, "signals": sigs, "score": new_score}
