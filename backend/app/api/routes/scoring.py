from __future__ import annotations

import json
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import get_db, require_permission
from app.db.sqlite_store import SQLiteStore, utcnow_iso
from app.services.scoring_engine import get_scoring_weights, score_company

router = APIRouter(prefix="/api/scoring", tags=["scoring"])


class UpdateWeightsRequest(BaseModel):
    weights: Dict[str, float]


@router.get("/weights")
def read_weights(
    _user: dict = Depends(require_permission("scoring:read")),
    store: SQLiteStore = Depends(get_db),
):
    return {"weights": get_scoring_weights(store)}


@router.put("/weights")
def update_weights(
    body: UpdateWeightsRequest,
    actor: dict = Depends(require_permission("scoring:configure")),
    store: SQLiteStore = Depends(get_db),
):
    current = get_scoring_weights(store)
    for k, v in body.weights.items():
        if k in current:
            current[k] = float(v)
    store.execute(
        "UPDATE integration_configs SET config_json = ?, updated_at = ? WHERE provider = 'scoring_weights'",
        (json.dumps(current), utcnow_iso()),
    )
    store.add_audit_log(actor["email"], "update_scoring_weights", "scoring_weights", "", current)
    return {"weights": current}


@router.post("/recalculate/{company_id}")
def recalculate_company_score(
    company_id: str,
    actor: dict = Depends(require_permission("scoring:read")),
    store: SQLiteStore = Depends(get_db),
):
    try:
        res = score_company(store, company_id)
        store.add_audit_log(actor["email"], "recalculate_score", "company", company_id)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/history/{company_id}")
def get_score_history(
    company_id: str,
    _user: dict = Depends(require_permission("scoring:read")),
    store: SQLiteStore = Depends(get_db),
):
    rows = store.query_all(
        "SELECT * FROM score_history WHERE company_id = ? ORDER BY recorded_at DESC LIMIT 50",
        (company_id,),
    )
    return {"items": rows}
