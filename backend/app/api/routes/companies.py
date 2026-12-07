from __future__ import annotations

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.deps import get_db, require_permission
from app.db.sqlite_store import SQLiteStore
from app.services.discovery import create_or_get_company, enrich_company_from_public_web, import_companies_csv
from app.services.scoring_engine import score_company

router = APIRouter(prefix="/api/companies", tags=["companies"])


class CreateCompanyRequest(BaseModel):
    name: str = Field(..., min_length=1)
    domain: str = Field(..., min_length=3)
    industry: str = "Unknown"
    geography: str = "Unknown"
    employee_range: str = "Unknown"
    description: str = ""


class CsvImportRequest(BaseModel):
    csv_text: str = Field(..., min_length=5)


@router.get("")
def list_companies(
    q: Optional[str] = Query(default=None),
    tier: Optional[str] = Query(default=None),
    _user: dict = Depends(require_permission("accounts:read")),
    store: SQLiteStore = Depends(get_db),
):
    sql = """
        SELECT c.*, COALESCE(s.gtm_intent_score, 0) AS gtm_intent_score,
               COALESCE(s.priority_tier, 'Insufficient Data') AS priority_tier,
               COALESCE(s.data_quality_score, 0) AS data_quality_score
        FROM companies c
        LEFT JOIN account_scores s ON c.id = s.company_id
        WHERE 1=1
    """
    params: list = []
    if q:
        sql += " AND (LOWER(c.name) LIKE ? OR LOWER(c.normalized_domain) LIKE ?)"
        like = f"%{q.strip().lower()}%"
        params.extend([like, like])
    if tier:
        sql += " AND COALESCE(s.priority_tier, 'Insufficient Data') = ?"
        params.append(tier)
    sql += " ORDER BY gtm_intent_score DESC, c.created_at DESC"
    return {"items": store.query_all(sql, tuple(params))}


@router.post("")
def create_company(
    body: CreateCompanyRequest,
    actor: dict = Depends(require_permission("accounts:write")),
    store: SQLiteStore = Depends(get_db),
):
    try:
        comp, created = create_or_get_company(
            store,
            name=body.name,
            domain=body.domain,
            industry=body.industry,
            geography=body.geography,
            employee_range=body.employee_range,
            description=body.description,
            source_name="manual_ui",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    score_company(store, comp["id"])
    store.add_audit_log(actor["email"], "create_company", "company", comp["id"], {"created": created})
    return {"company": comp, "created": created}


@router.post("/import-csv")
def import_csv(
    body: CsvImportRequest,
    actor: dict = Depends(require_permission("accounts:write")),
    store: SQLiteStore = Depends(get_db),
):
    res = import_companies_csv(store, body.csv_text)
    for cid in res["company_ids"]:
        score_company(store, cid)
    store.add_audit_log(actor["email"], "import_csv", "company", "", {"created": res["created"], "duplicates": res["duplicates"]})
    return res


@router.post("/{company_id}/enrich")
def enrich_company(
    company_id: str,
    deep_crawl: bool = Query(default=True),
    include_sec_edgar: bool = Query(default=False),
    actor: dict = Depends(require_permission("accounts:write")),
    store: SQLiteStore = Depends(get_db),
):
    try:
        res = enrich_company_from_public_web(
            store,
            company_id,
            deep_crawl=deep_crawl,
            include_sec_edgar=include_sec_edgar,
        )
        score_company(store, company_id)
        store.add_audit_log(actor["email"], "enrich_company", "company", company_id, res)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{company_id}/brief-export")
def export_account_brief_markdown(
    company_id: str,
    _user: dict = Depends(require_permission("accounts:read")),
    store: SQLiteStore = Depends(get_db),
):
    comp = store.query_one("SELECT * FROM companies WHERE id = ?", (company_id,))
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found.")
    score = store.query_one("SELECT * FROM account_scores WHERE company_id = ?", (company_id,))
    sigs = store.query_all(
        "SELECT category, confidence, evidence_excerpt, source_url FROM signal_observations WHERE company_id = ? AND verification_status = 'TRUE'",
        (company_id,),
    )
    contacts = store.query_all("SELECT full_name, job_title, buying_committee_role FROM contacts WHERE company_id = ?", (company_id,))
    brief = store.query_one("SELECT summary, recommended_next_action FROM ai_research_briefs WHERE company_id = ? ORDER BY created_at DESC LIMIT 1", (company_id,))

    md_lines = [
        f"# Account Intelligence Brief: {comp['name']} ({comp['normalized_domain']})",
        f"- **Industry**: {comp['industry']} | **Geography**: {comp['geography']} | **Size**: {comp['employee_range']}",
        f"- **GTM Intent Score**: {score['gtm_intent_score'] if score else 0} / 100 (**{score['priority_tier'] if score else 'Insufficient Data'}**)",
        "",
        "## Executive Summary",
        brief["summary"] if brief else "Run AI Research to generate an executive summary.",
        "",
        "## Recommended Next Action",
        brief["recommended_next_action"] if brief else "Review verified signals and assign account owner.",
        "",
        f"## Verified Buying Signals ({len(sigs)})",
    ]
    for s in sigs:
        md_lines.append(f"- **{s['category']}** (confidence {s['confidence']}): {s['evidence_excerpt']} ([source]({s['source_url']}))")
    md_lines.append("")
    md_lines.append(f"## Buying Committee & Contacts ({len(contacts)})")
    for ct in contacts:
        md_lines.append(f"- **{ct['full_name']}** — {ct['job_title']} ({ct['buying_committee_role']})")

    return {"filename": f"{comp['normalized_domain']}_brief.md", "markdown": "\n".join(md_lines)}


@router.get("/compare")
def compare_companies(
    ids: str = Query(..., description="Comma-separated company IDs"),
    _user: dict = Depends(require_permission("accounts:read")),
    store: SQLiteStore = Depends(get_db),
):
    id_list = [i.strip() for i in ids.split(",") if i.strip()]
    if len(id_list) < 2:
        raise HTTPException(status_code=400, detail="Provide at least 2 company IDs to compare.")
    out = []
    for cid in id_list[:5]:
        comp = store.query_one("SELECT * FROM companies WHERE id = ?", (cid,))
        if not comp:
            continue
        sc = store.query_one("SELECT * FROM account_scores WHERE company_id = ?", (cid,))
        sigs = store.query_all("SELECT category, confidence, verification_status FROM signal_observations WHERE company_id = ? AND verification_status = 'TRUE'", (cid,))
        contacts = store.query_all("SELECT id FROM contacts WHERE company_id = ?", (cid,))
        out.append({"company": comp, "score": sc, "true_signals": sigs, "contact_count": len(contacts)})
    return {"items": out}


@router.get("/{company_id}/360")
def account_360(
    company_id: str,
    _user: dict = Depends(require_permission("accounts:read")),
    store: SQLiteStore = Depends(get_db),
):
    comp = store.query_one("SELECT * FROM companies WHERE id = ?", (company_id,))
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found.")
    domains = store.query_all("SELECT * FROM company_domains WHERE company_id = ?", (company_id,))
    sources = store.query_all("SELECT * FROM company_sources WHERE company_id = ?", (company_id,))
    contacts = store.query_all("SELECT * FROM contacts WHERE company_id = ? ORDER BY created_at DESC", (company_id,))
    committee = store.query_all("SELECT * FROM buying_committees WHERE company_id = ?", (company_id,))
    signals = store.query_all("SELECT * FROM signal_observations WHERE company_id = ? ORDER BY last_observed_at DESC", (company_id,))
    evidence = store.query_all("SELECT * FROM evidence_documents WHERE company_id = ? ORDER BY collected_at DESC", (company_id,))
    score = store.query_one("SELECT * FROM account_scores WHERE company_id = ?", (company_id,))
    score_hist = store.query_all("SELECT * FROM score_history WHERE company_id = ? ORDER BY recorded_at DESC LIMIT 20", (company_id,))
    briefs = store.query_all("SELECT * FROM ai_research_briefs WHERE company_id = ? ORDER BY created_at DESC LIMIT 5", (company_id,))
    recs = store.query_all("SELECT * FROM sales_recommendations WHERE company_id = ? ORDER BY created_at DESC LIMIT 5", (company_id,))
    crm_syncs = store.query_all("SELECT * FROM crm_sync_records WHERE company_id = ? ORDER BY synced_at DESC LIMIT 10", (company_id,))
    alerts = store.query_all("SELECT * FROM alert_records WHERE company_id = ? ORDER BY created_at DESC LIMIT 10", (company_id,))

    warnings = []
    if comp["enrichment_status"] != "enriched":
        warnings.append("Company public web enrichment has not completed.")
    if not contacts:
        warnings.append("No buying committee contacts identified.")
    if not evidence:
        warnings.append("No public evidence documents collected.")

    return {
        "company": comp,
        "domains": domains,
        "sources": sources,
        "contacts": contacts,
        "buying_committee": committee,
        "signals": signals,
        "evidence": evidence,
        "score": score,
        "score_history": score_hist,
        "ai_briefs": briefs,
        "sales_recommendations": recs,
        "crm_syncs": crm_syncs,
        "alerts": alerts,
        "data_quality_warnings": warnings,
    }


@router.delete("/{company_id}")
def delete_company(
    company_id: str,
    actor: dict = Depends(require_permission("accounts:delete")),
    store: SQLiteStore = Depends(get_db),
):
    deleted = store.execute("DELETE FROM companies WHERE id = ?", (company_id,))
    if not deleted:
        raise HTTPException(status_code=404, detail="Company not found.")
    store.add_audit_log(actor["email"], "delete_company", "company", company_id)
    return {"deleted": True}
