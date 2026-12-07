from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.deps import get_db, require_permission
from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso
from app.services.pipeline import cancel_pipeline_run, retry_failed_stage, run_gtm_pipeline

router = APIRouter(prefix="/api/automation", tags=["automation"])


class RunPipelineRequest(BaseModel):
    company_ids: Optional[List[str]] = None
    skip_web_fetch: bool = False


class CreateScheduleRequest(BaseModel):
    name: str = Field(..., min_length=2)
    job_type: str = "full_gtm_pipeline"
    interval_minutes: int = Field(360, ge=5, le=10080)


@router.post("/run")
def trigger_pipeline(
    body: RunPipelineRequest,
    actor: dict = Depends(require_permission("automation:run")),
    store: SQLiteStore = Depends(get_db),
):
    try:
        res = run_gtm_pipeline(
            store,
            trigger_type="manual",
            company_ids=body.company_ids,
            skip_web_fetch=body.skip_web_fetch,
        )
        store.add_audit_log(actor["email"], "run_pipeline", "pipeline_run", res["run"]["id"])
        return res
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/runs")
def list_runs(
    _user: dict = Depends(require_permission("automation:read")),
    store: SQLiteStore = Depends(get_db),
):
    runs = store.query_all("SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT 50")
    return {"items": runs}


@router.get("/runs/{run_id}")
def get_run_detail(
    run_id: str,
    _user: dict = Depends(require_permission("automation:read")),
    store: SQLiteStore = Depends(get_db),
):
    run = store.query_one("SELECT * FROM pipeline_runs WHERE id = ?", (run_id,))
    if not run:
        raise HTTPException(status_code=404, detail="Pipeline run not found.")
    stages = store.query_all("SELECT * FROM pipeline_stages WHERE run_id = ? ORDER BY stage_order ASC", (run_id,))
    return {"run": run, "stages": stages}


@router.post("/runs/{run_id}/cancel")
def cancel_run(
    run_id: str,
    actor: dict = Depends(require_permission("automation:run")),
    store: SQLiteStore = Depends(get_db),
):
    try:
        res = cancel_pipeline_run(store, run_id)
        store.add_audit_log(actor["email"], "cancel_pipeline", "pipeline_run", run_id)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/stages/{stage_id}/retry")
def retry_stage(
    stage_id: str,
    actor: dict = Depends(require_permission("automation:run")),
    store: SQLiteStore = Depends(get_db),
):
    try:
        res = retry_failed_stage(store, stage_id)
        store.add_audit_log(actor["email"], "retry_stage", "pipeline_stage", stage_id)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/schedules")
def list_schedules(
    _user: dict = Depends(require_permission("automation:read")),
    store: SQLiteStore = Depends(get_db),
):
    return {"items": store.query_all("SELECT * FROM scheduled_jobs ORDER BY created_at DESC")}


@router.post("/schedules")
def create_schedule(
    body: CreateScheduleRequest,
    actor: dict = Depends(require_permission("automation:schedule")),
    store: SQLiteStore = Depends(get_db),
):
    jid = new_uuid_str()
    now = datetime.now(timezone.utc)
    nxt = (now + timedelta(minutes=body.interval_minutes)).isoformat()
    store.execute(
        """
        INSERT INTO scheduled_jobs (id, name, job_type, interval_minutes, is_paused, next_run_at, created_at)
        VALUES (?, ?, ?, ?, 0, ?, ?)
        """,
        (jid, body.name.strip(), body.job_type, body.interval_minutes, nxt, now.isoformat()),
    )
    store.add_audit_log(actor["email"], "create_schedule", "scheduled_job", jid)
    return store.query_one("SELECT * FROM scheduled_jobs WHERE id = ?", (jid,))


@router.post("/schedules/{job_id}/toggle")
def toggle_schedule(
    job_id: str,
    actor: dict = Depends(require_permission("automation:schedule")),
    store: SQLiteStore = Depends(get_db),
):
    job = store.query_one("SELECT * FROM scheduled_jobs WHERE id = ?", (job_id,))
    if not job:
        raise HTTPException(status_code=404, detail="Schedule not found.")
    new_paused = 0 if job["is_paused"] else 1
    store.execute("UPDATE scheduled_jobs SET is_paused = ? WHERE id = ?", (new_paused, job_id))
    store.add_audit_log(actor["email"], "toggle_schedule", "scheduled_job", job_id, {"is_paused": bool(new_paused)})
    return store.query_one("SELECT * FROM scheduled_jobs WHERE id = ?", (job_id,))
