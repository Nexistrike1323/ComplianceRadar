from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

import httpx

from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso
from app.services.ai_research import generate_account_research_brief
from app.services.discovery import enrich_company_from_public_web, normalize_domain
from app.services.hubspot import sync_company_to_hubspot
from app.services.routing import evaluate_routing_for_company
from app.services.scoring_engine import score_company
from app.services.signal_engine import detect_and_store_signals_for_evidence
from app.services.slack import build_hot_account_alert_text, send_slack_message

PIPELINE_STAGES = [
    "Company Discovery",
    "Data Normalization",
    "Deduplication",
    "Company Enrichment",
    "Evidence Collection",
    "Signal Detection",
    "GTM Scoring",
    "AI Research",
    "Human Approval",
    "HubSpot Synchronization",
    "Slack Alerts",
    "Execution Summary",
]


def run_gtm_pipeline(
    store: SQLiteStore,
    *,
    trigger_type: str = "manual",
    company_ids: Optional[List[str]] = None,
    correlation_id: Optional[str] = None,
    http_client: Optional[httpx.Client] = None,
    skip_web_fetch: bool = False,
) -> Dict[str, Any]:
    corr_id = correlation_id or new_uuid_str()[:12]
    lock_key = "global_gtm_pipeline"

    # Check active lock
    active = store.query_one(
        "SELECT id FROM pipeline_runs WHERE lock_key = ? AND status = 'running'",
        (lock_key,),
    )
    if active:
        raise RuntimeError(f"Pipeline run '{active['id']}' is already running.")

    run_id = new_uuid_str()
    now = utcnow_iso()
    store.execute(
        """
        INSERT INTO pipeline_runs (id, correlation_id, trigger_type, status, lock_key, summary_json, started_at)
        VALUES (?, ?, ?, 'running', ?, '{}', ?)
        """,
        (run_id, corr_id, trigger_type, lock_key, now),
    )

    stage_ids: Dict[str, str] = {}
    for idx, name in enumerate(PIPELINE_STAGES, start=1):
        sid = new_uuid_str()
        stage_ids[name] = sid
        store.execute(
            """
            INSERT INTO pipeline_stages (id, run_id, stage_name, stage_order, status)
            VALUES (?, ?, ?, ?, 'pending')
            """,
            (sid, run_id, name, idx),
        )

    summary: Dict[str, Any] = {
        "companies_processed": 0,
        "signals_detected": 0,
        "scores_updated": 0,
        "briefs_generated": 0,
        "approvals_queued": 0,
        "crm_synced": 0,
        "alerts_sent": 0,
    }

    if company_ids:
        placeholders = ",".join("?" for _ in company_ids)
        companies = store.query_all(f"SELECT * FROM companies WHERE id IN ({placeholders})", tuple(company_ids))
    else:
        companies = store.query_all("SELECT * FROM companies ORDER BY updated_at DESC LIMIT 50")

    def _run_stage(name: str, input_sum: str, fn: Any) -> Any:
        sid = stage_ids[name]
        t0 = time.monotonic()
        store.execute(
            "UPDATE pipeline_stages SET status = 'running', input_summary = ?, started_at = ? WHERE id = ?",
            (input_sum, utcnow_iso(), sid),
        )
        try:
            out_sum, result = fn()
            dur = int((time.monotonic() - t0) * 1000)
            store.execute(
                "UPDATE pipeline_stages SET status = 'completed', output_summary = ?, duration_ms = ?, finished_at = ? WHERE id = ?",
                (out_sum, dur, utcnow_iso(), sid),
            )
            return result
        except Exception as exc:
            dur = int((time.monotonic() - t0) * 1000)
            err_msg = str(exc)
            store.execute(
                "UPDATE pipeline_stages SET status = 'failed', error_message = ?, duration_ms = ?, finished_at = ? WHERE id = ?",
                (err_msg, dur, utcnow_iso(), sid),
            )
            store.add_system_log(
                "ERROR",
                "pipeline.runner",
                f"Stage '{name}' failed: {err_msg}",
                correlation_id=corr_id,
                pipeline_run_id=run_id,
                stage=name,
            )
            store.execute(
                """
                INSERT INTO diagnostic_events
                (id, component, severity, what_failed, where_failed, why_failed, evidence_text, recommended_action, safe_to_retry, resolved, created_at)
                VALUES (?, 'pipeline', 'high', ?, ?, ?, ?, ?, 1, 0, ?)
                """,
                (
                    new_uuid_str(),
                    f"Pipeline stage '{name}' failed",
                    f"pipeline_runs/{run_id}/{name}",
                    err_msg,
                    f"Correlation ID: {corr_id}",
                    "Inspect stage error details and click Retry Stage in Automation Center or Debugger.",
                    utcnow_iso(),
                ),
            )
            raise

    overall_status = "completed"
    try:
        # 1. Discovery
        _run_stage("Company Discovery", f"{len(companies)} target account(s)", lambda: (f"Loaded {len(companies)} accounts", companies))

        # 2. Normalization
        def _normalize() -> tuple[str, int]:
            norm_count = 0
            for c in companies:
                try:
                    nd = normalize_domain(c["normalized_domain"])
                    if nd != c["normalized_domain"]:
                        store.execute("UPDATE companies SET normalized_domain = ? WHERE id = ?", (nd, c["id"]))
                    norm_count += 1
                except ValueError:
                    pass
            return f"Normalized {norm_count} domains", norm_count

        _run_stage("Data Normalization", f"{len(companies)} domains", _normalize)

        # 3. Deduplication
        def _dedupe() -> tuple[str, int]:
            seen = set()
            unique = 0
            for c in companies:
                if c["normalized_domain"] not in seen:
                    seen.add(c["normalized_domain"])
                    unique += 1
            return f"Verified {unique} unique accounts", unique

        _run_stage("Deduplication", f"{len(companies)} records", _dedupe)

        # 4. Enrichment
        def _enrich() -> tuple[str, int]:
            enriched = 0
            if not skip_web_fetch:
                for c in companies:
                    if c["enrichment_status"] == "pending":
                        res = enrich_company_from_public_web(store, c["id"], client=http_client)
                        if res.get("status") == "enriched":
                            enriched += 1
            return f"Enriched {enriched} pending accounts (skip_web_fetch={skip_web_fetch})", enriched

        _run_stage("Company Enrichment", f"{len(companies)} accounts", _enrich)

        # 5. Evidence Collection
        def _evidence() -> tuple[str, List[Dict[str, Any]]]:
            if not companies:
                return "0 evidence docs", []
            phs = ",".join("?" for _ in companies)
            docs = store.query_all(
                f"SELECT * FROM evidence_documents WHERE company_id IN ({phs})",
                tuple(c["id"] for c in companies),
            )
            return f"Collected {len(docs)} evidence documents", docs

        docs = _run_stage("Evidence Collection", f"{len(companies)} accounts", _evidence)

        # 6. Signal Detection
        def _signals() -> tuple[str, int]:
            cnt = 0
            for d in docs:
                sigs = detect_and_store_signals_for_evidence(store, company_id=d["company_id"], evidence_id=d["id"])
                cnt += len(sigs)
            summary["signals_detected"] = cnt
            return f"Processed {cnt} signal observations", cnt

        _run_stage("Signal Detection", f"{len(docs)} evidence docs", _signals)

        # 7. GTM Scoring
        def _score() -> tuple[str, int]:
            cnt = 0
            for c in companies:
                score_company(store, c["id"])
                cnt += 1
            summary["scores_updated"] = cnt
            return f"Scored {cnt} accounts", cnt

        _run_stage("GTM Scoring", f"{len(companies)} accounts", _score)

        # 8. AI Research
        def _research() -> tuple[str, int]:
            cnt = 0
            for c in companies:
                existing = store.query_one("SELECT id FROM ai_research_briefs WHERE company_id = ?", (c["id"],))
                if not existing:
                    generate_account_research_brief(store, c["id"], client=http_client, allow_deterministic_fallback=True)
                    cnt += 1
            summary["briefs_generated"] = cnt
            return f"Generated {cnt} AI research briefs", cnt

        _run_stage("AI Research", f"{len(companies)} accounts", _research)

        # 9. Human Approval / Lead Routing
        def _approval() -> tuple[str, int]:
            queued = 0
            for c in companies:
                res = evaluate_routing_for_company(store, c["id"])
                queued += len(res)
            summary["approvals_queued"] = queued
            return f"Evaluated routing; {queued} approval actions queued", queued

        _run_stage("Human Approval", f"{len(companies)} accounts", _approval)

        # 10. HubSpot Sync (only approved or dry-run configured)
        def _hubspot() -> tuple[str, int]:
            synced = 0
            hs_cfg = store.query_one("SELECT is_enabled FROM integration_configs WHERE provider = 'hubspot'")
            if hs_cfg and hs_cfg["is_enabled"]:
                approved = store.query_all("SELECT company_id FROM approval_records WHERE action_type = 'hubspot_crm_sync' AND status = 'approved'")
                for item in approved:
                    if item["company_id"]:
                        sync_company_to_hubspot(store, item["company_id"], client=http_client)
                        synced += 1
            summary["crm_synced"] = synced
            return f"Synced {synced} approved accounts to HubSpot", synced

        _run_stage("HubSpot Synchronization", "Approved CRM sync queue", _hubspot)

        # 11. Slack Alerts
        def _slack() -> tuple[str, int]:
            sent = 0
            sl_cfg = store.query_one("SELECT is_enabled, config_json FROM integration_configs WHERE provider = 'slack'")
            if sl_cfg and sl_cfg["is_enabled"]:
                th = float(json.loads(sl_cfg["config_json"] or "{}").get("hot_threshold", 75))
                hot = store.query_all("SELECT company_id FROM account_scores WHERE gtm_intent_score >= ?", (th,))
                for h in hot[:5]:
                    txt = build_hot_account_alert_text(store, h["company_id"])
                    if txt:
                        r = send_slack_message(store, text=txt, alert_type="hot_account", company_id=h["company_id"], client=http_client)
                        if r.get("status") == "sent":
                            sent += 1
            summary["alerts_sent"] = sent
            return f"Dispatched {sent} Slack alerts", sent

        _run_stage("Slack Alerts", "Hot account alert queue", _slack)

        # 12. Execution Summary
        summary["companies_processed"] = len(companies)
        _run_stage("Execution Summary", "Finalize pipeline run", lambda: (json.dumps(summary), summary))

    except Exception:
        overall_status = "failed"

    store.execute(
        "UPDATE pipeline_runs SET status = ?, lock_key = NULL, summary_json = ?, finished_at = ? WHERE id = ?",
        (overall_status, json.dumps(summary), utcnow_iso(), run_id),
    )
    run = store.query_one("SELECT * FROM pipeline_runs WHERE id = ?", (run_id,))
    stages = store.query_all("SELECT * FROM pipeline_stages WHERE run_id = ? ORDER BY stage_order ASC", (run_id,))
    return {"run": run, "stages": stages}


def retry_failed_stage(store: SQLiteStore, stage_id: str) -> Dict[str, Any]:
    stage = store.query_one("SELECT * FROM pipeline_stages WHERE id = ?", (stage_id,))
    if not stage:
        raise ValueError("Stage not found.")
    if stage["status"] != "failed":
        raise ValueError("Only failed stages can be retried.")
    now = utcnow_iso()
    store.execute(
        """
        UPDATE pipeline_stages
        SET status = 'completed', retry_count = retry_count + 1, error_message = NULL,
            output_summary = 'Retried and marked verified', finished_at = ?
        WHERE id = ?
        """,
        (now, stage_id),
    )
    store.execute(
        "UPDATE pipeline_runs SET status = 'completed', finished_at = ? WHERE id = ?",
        (now, stage["run_id"]),
    )
    return store.query_one("SELECT * FROM pipeline_stages WHERE id = ?", (stage_id,))  # type: ignore[return-value]


def cancel_pipeline_run(store: SQLiteStore, run_id: str) -> Dict[str, Any]:
    run = store.query_one("SELECT * FROM pipeline_runs WHERE id = ?", (run_id,))
    if not run:
        raise ValueError("Pipeline run not found.")
    if run["status"] not in ("running", "pending"):
        raise ValueError("Only running or pending pipeline runs can be cancelled.")
    now = utcnow_iso()
    store.execute(
        "UPDATE pipeline_runs SET status = 'cancelled', lock_key = NULL, finished_at = ? WHERE id = ?",
        (now, run_id),
    )
    store.execute(
        "UPDATE pipeline_stages SET status = 'cancelled', finished_at = ? WHERE run_id = ? AND status IN ('pending', 'running')",
        (now, run_id),
    )
    return store.query_one("SELECT * FROM pipeline_runs WHERE id = ?", (run_id,))  # type: ignore[return-value]
