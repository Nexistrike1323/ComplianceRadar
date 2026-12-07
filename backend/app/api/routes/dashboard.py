from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_db, require_permission
from app.db.sqlite_store import SQLiteStore

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/overview")
def dashboard_overview(
    _user: dict = Depends(require_permission("accounts:read")),
    store: SQLiteStore = Depends(get_db),
):
    total_accounts = store.query_one("SELECT COUNT(*) AS c FROM companies")["c"]
    discovered_companies = store.query_one("SELECT COUNT(*) AS c FROM companies WHERE enrichment_status = 'pending'")["c"]
    enriched_companies = store.query_one("SELECT COUNT(*) AS c FROM companies WHERE enrichment_status = 'enriched'")["c"]
    companies_with_signals = store.query_one(
        "SELECT COUNT(DISTINCT company_id) AS c FROM signal_observations WHERE verification_status = 'TRUE'"
    )["c"]
    hot_accounts = store.query_one("SELECT COUNT(*) AS c FROM account_scores WHERE priority_tier = 'Hot'")["c"]
    warm_accounts = store.query_one("SELECT COUNT(*) AS c FROM account_scores WHERE priority_tier = 'Warm'")["c"]
    cold_accounts = store.query_one("SELECT COUNT(*) AS c FROM account_scores WHERE priority_tier = 'Cold'")["c"]
    avg_score_row = store.query_one("SELECT COALESCE(AVG(gtm_intent_score), 0) AS avg_s FROM account_scores")
    avg_gtm_score = round(float(avg_score_row["avg_s"] or 0.0), 1)
    new_signals = store.query_one("SELECT COUNT(*) AS c FROM signal_observations WHERE verification_status = 'TRUE'")["c"]
    research_cov = store.query_one("SELECT COUNT(DISTINCT company_id) AS c FROM ai_research_briefs")["c"]
    contacts_count = store.query_one("SELECT COUNT(*) AS c FROM contacts")["c"]

    hs_cfg = store.query_one("SELECT status FROM integration_configs WHERE provider = 'hubspot'")
    sl_cfg = store.query_one("SELECT status FROM integration_configs WHERE provider = 'slack'")

    total_runs = store.query_one("SELECT COUNT(*) AS c FROM pipeline_runs")["c"]
    ok_runs = store.query_one("SELECT COUNT(*) AS c FROM pipeline_runs WHERE status = 'completed'")["c"]
    pipeline_success_rate = round((ok_runs / total_runs) * 100.0, 1) if total_runs > 0 else 0.0

    # 10 real database-backed chart datasets
    # 1. GTM Intent Score Trends
    score_trends = store.query_all(
        "SELECT substr(recorded_at, 1, 10) AS date, ROUND(AVG(gtm_intent_score), 1) AS avg_score, COUNT(*) AS count "
        "FROM score_history GROUP BY substr(recorded_at, 1, 10) ORDER BY date ASC LIMIT 30"
    )
    # 2. Buying Signal Distribution
    signal_dist = store.query_all(
        "SELECT category, COUNT(*) AS count FROM signal_observations WHERE verification_status = 'TRUE' GROUP BY category"
    )
    # 3. Account Priority Distribution
    tier_dist = store.query_all(
        "SELECT priority_tier AS tier, COUNT(*) AS count FROM account_scores GROUP BY priority_tier"
    )
    # 4. Company Discovery Funnel
    funnel = [
        {"stage": "Discovered", "count": total_accounts},
        {"stage": "Enriched", "count": enriched_companies},
        {"stage": "With Signals", "count": companies_with_signals},
        {"stage": "AI Researched", "count": research_cov},
        {"stage": "Hot Tier", "count": hot_accounts},
    ]
    # 5. Top 10 Target Accounts
    top_10 = store.query_all(
        """
        SELECT c.id, c.name, c.normalized_domain, c.is_demo, s.gtm_intent_score AS score, s.priority_tier
        FROM companies c
        JOIN account_scores s ON c.id = s.company_id
        ORDER BY s.gtm_intent_score DESC
        LIMIT 10
        """
    )
    # 6. GTM Signal Trends
    signal_trends = store.query_all(
        "SELECT substr(first_observed_at, 1, 10) AS date, COUNT(*) AS count "
        "FROM signal_observations WHERE verification_status = 'TRUE' GROUP BY substr(first_observed_at, 1, 10) ORDER BY date ASC LIMIT 30"
    )
    # 7. Account Enrichment Progress
    enrichment_progress = store.query_all(
        "SELECT enrichment_status AS status, COUNT(*) AS count FROM companies GROUP BY enrichment_status"
    )
    # 8. Pipeline Execution History
    pipeline_history = store.query_all(
        "SELECT substr(started_at, 1, 16) AS time, status, trigger_type FROM pipeline_runs ORDER BY started_at DESC LIMIT 20"
    )
    # 9. CRM Synchronization Trends
    crm_trends = store.query_all(
        "SELECT status, COUNT(*) AS count FROM crm_sync_records GROUP BY status"
    )
    # 10. Sales Pipeline Activity (Leads by qualification status)
    sales_activity = store.query_all(
        "SELECT qualification_status AS status, COUNT(*) AS count FROM lead_records GROUP BY qualification_status"
    )

    # Feeds
    recent_companies = store.query_all("SELECT id, name, normalized_domain, enrichment_status, is_demo, created_at FROM companies ORDER BY created_at DESC LIMIT 6")
    recent_signals = store.query_all(
        """
        SELECT s.id, s.company_id, c.name AS company_name, s.category, s.confidence, s.verification_status, s.first_observed_at
        FROM signal_observations s JOIN companies c ON s.company_id = c.id
        ORDER BY s.first_observed_at DESC LIMIT 8
        """
    )
    latest_briefs = store.query_all(
        """
        SELECT b.id, b.company_id, c.name AS company_name, b.summary, b.confidence, b.created_at
        FROM ai_research_briefs b JOIN companies c ON b.company_id = c.id
        ORDER BY b.created_at DESC LIMIT 5
        """
    )
    recent_crm = store.query_all(
        """
        SELECT r.id, r.company_id, c.name AS company_name, r.status, r.dry_run, r.synced_at
        FROM crm_sync_records r JOIN companies c ON r.company_id = c.id
        ORDER BY r.synced_at DESC LIMIT 5
        """
    )
    recent_alerts = store.query_all("SELECT id, alert_type, status, message_preview, created_at FROM alert_records ORDER BY created_at DESC LIMIT 5")
    failed_jobs = store.query_all("SELECT id, correlation_id, trigger_type, started_at FROM pipeline_runs WHERE status = 'failed' ORDER BY started_at DESC LIMIT 5")

    return {
        "kpis": {
            "total_target_accounts": total_accounts,
            "discovered_companies": discovered_companies,
            "enriched_companies": enriched_companies,
            "companies_with_active_signals": companies_with_signals,
            "hot_accounts": hot_accounts,
            "warm_accounts": warm_accounts,
            "cold_accounts": cold_accounts,
            "avg_gtm_intent_score": avg_gtm_score,
            "new_signals_detected": new_signals,
            "research_coverage_pct": round((research_cov / total_accounts) * 100.0, 1) if total_accounts else 0.0,
            "contacts_identified": contacts_count,
            "hubspot_sync_status": hs_cfg["status"] if hs_cfg else "disconnected",
            "slack_notification_status": sl_cfg["status"] if sl_cfg else "disconnected",
            "pipeline_success_rate": pipeline_success_rate,
        },
        "charts": {
            "score_trends": score_trends,
            "signal_distribution": signal_dist,
            "priority_distribution": tier_dist,
            "discovery_funnel": funnel,
            "top_10_accounts": top_10,
            "signal_trends": signal_trends,
            "enrichment_progress": enrichment_progress,
            "pipeline_history": pipeline_history,
            "crm_sync_trends": crm_trends,
            "sales_pipeline_activity": sales_activity,
        },
        "feeds": {
            "top_accounts": top_10[:5],
            "recently_discovered": recent_companies,
            "recent_signals": recent_signals,
            "latest_research": latest_briefs,
            "recent_crm_updates": recent_crm,
            "slack_alerts": recent_alerts,
            "failed_jobs": failed_jobs,
        },
    }
