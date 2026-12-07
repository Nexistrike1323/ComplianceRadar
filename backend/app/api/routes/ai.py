from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_db, require_permission
from app.db.sqlite_store import SQLiteStore
from app.services.ai_research import generate_account_research_brief, get_ai_config, test_ollama_connection
from app.services.routing import generate_sales_assistant_draft

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/config")
def read_ai_config(
    _user: dict = Depends(require_permission("accounts:read")),
    store: SQLiteStore = Depends(get_db),
):
    return get_ai_config(store)


@router.post("/test-ollama")
def test_ollama(
    _user: dict = Depends(require_permission("ai:run")),
    store: SQLiteStore = Depends(get_db),
):
    return test_ollama_connection(store)


@router.get("/briefs")
def list_briefs(
    _user: dict = Depends(require_permission("accounts:read")),
    store: SQLiteStore = Depends(get_db),
):
    rows = store.query_all(
        """
        SELECT b.*, c.name AS company_name, c.normalized_domain
        FROM ai_research_briefs b
        JOIN companies c ON b.company_id = c.id
        ORDER BY b.created_at DESC LIMIT 100
        """
    )
    return {"items": rows}


@router.post("/research/{company_id}")
def run_ai_research(
    company_id: str,
    actor: dict = Depends(require_permission("ai:run")),
    store: SQLiteStore = Depends(get_db),
):
    try:
        brief = generate_account_research_brief(store, company_id, allow_deterministic_fallback=True)
        store.add_audit_log(actor["email"], "run_ai_research", "company", company_id)
        return brief
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/recommendations")
def list_recommendations(
    _user: dict = Depends(require_permission("leads:read")),
    store: SQLiteStore = Depends(get_db),
):
    rows = store.query_all(
        """
        SELECT r.*, c.name AS company_name, c.normalized_domain
        FROM sales_recommendations r
        JOIN companies c ON r.company_id = c.id
        ORDER BY r.created_at DESC LIMIT 100
        """
    )
    return {"items": rows}


@router.post("/sales-assistant/{company_id}")
def run_sales_assistant(
    company_id: str,
    actor: dict = Depends(require_permission("ai:run")),
    store: SQLiteStore = Depends(get_db),
):
    try:
        rec = generate_sales_assistant_draft(store, company_id)
        store.add_audit_log(actor["email"], "generate_sales_draft", "company", company_id)
        return rec
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
