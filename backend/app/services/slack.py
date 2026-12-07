from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import httpx

from app.core.config import get_settings
from app.core.logging_config import record_api_debug
from app.core.security import decrypt_secret
from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso


def _get_slack_cfg(store: SQLiteStore) -> Dict[str, Any]:
    settings = get_settings()
    row = store.query_one("SELECT * FROM integration_configs WHERE provider = 'slack'")
    cfg = json.loads(row["config_json"]) if row else {}
    webhook = ""
    if row and row.get("encrypted_secret"):
        webhook = decrypt_secret(row["encrypted_secret"])
    elif settings.slack_webhook_url:
        webhook = settings.slack_webhook_url
    return {
        "webhook_url": webhook,
        "hot_threshold": float(cfg.get("hot_threshold", 75)),
        "cooldown_minutes": int(cfg.get("cooldown_minutes", 60)),
    }


def send_slack_message(
    store: SQLiteStore,
    *,
    text: str,
    alert_type: str = "manual_test",
    company_id: Optional[str] = None,
    client: Optional[httpx.Client] = None,
) -> Dict[str, Any]:
    cfg = _get_slack_cfg(store)
    dedupe_key = hashlib.sha256(f"{company_id or 'global'}|{alert_type}|{text[:120]}".encode("utf-8")).hexdigest()

    # Cooldown / duplicate prevention (skip for manual_test)
    if alert_type != "manual_test":
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=cfg["cooldown_minutes"])).isoformat()
        recent = store.query_one(
            "SELECT id FROM alert_records WHERE dedupe_key = ? AND status = 'sent' AND created_at >= ?",
            (dedupe_key, cutoff),
        )
        if recent:
            return {"status": "suppressed_cooldown", "dedupe_key": dedupe_key}

    alert_id = new_uuid_str()
    now = utcnow_iso()
    if not cfg["webhook_url"]:
        store.execute(
            """
            INSERT INTO alert_records (id, company_id, channel, alert_type, dedupe_key, status, message_preview, error_message, created_at)
            VALUES (?, ?, 'slack', ?, ?, 'failed', ?, 'SLACK_WEBHOOK_URL not configured', ?)
            """,
            (alert_id, company_id, alert_type, dedupe_key, text[:500], now),
        )
        return {"id": alert_id, "status": "failed", "error": "SLACK_WEBHOOK_URL not configured"}

    owns = client is None
    http_client = client or httpx.Client(timeout=10.0)
    try:
        resp = http_client.post(cfg["webhook_url"], json={"text": text})
        record_api_debug({
            "endpoint": "https://hooks.slack.com/services/***REDACTED***",
            "method": "POST",
            "status_code": resp.status_code,
            "provider": "slack",
        })
        if resp.status_code in (200, 204):
            store.execute(
                """
                INSERT INTO alert_records (id, company_id, channel, alert_type, dedupe_key, status, message_preview, created_at)
                VALUES (?, ?, 'slack', ?, ?, 'sent', ?, ?)
                """,
                (alert_id, company_id, alert_type, dedupe_key, text[:500], now),
            )
            return {"id": alert_id, "status": "sent"}
        err = f"Slack HTTP {resp.status_code}: {resp.text[:200]}"
        store.execute(
            """
            INSERT INTO alert_records (id, company_id, channel, alert_type, dedupe_key, status, message_preview, error_message, created_at)
            VALUES (?, ?, 'slack', ?, ?, 'failed', ?, ?, ?)
            """,
            (alert_id, company_id, alert_type, dedupe_key, text[:500], err, now),
        )
        return {"id": alert_id, "status": "failed", "error": err}
    except Exception as exc:
        err = str(exc)
        store.execute(
            """
            INSERT INTO alert_records (id, company_id, channel, alert_type, dedupe_key, status, message_preview, error_message, created_at)
            VALUES (?, ?, 'slack', ?, ?, 'failed', ?, ?, ?)
            """,
            (alert_id, company_id, alert_type, dedupe_key, text[:500], err, now),
        )
        return {"id": alert_id, "status": "failed", "error": err}
    finally:
        if owns:
            http_client.close()


def build_hot_account_alert_text(store: SQLiteStore, company_id: str) -> str:
    company = store.query_one("SELECT * FROM companies WHERE id = ?", (company_id,))
    score = store.query_one("SELECT * FROM account_scores WHERE company_id = ?", (company_id,))
    signals = store.query_all(
        "SELECT category, evidence_excerpt FROM signal_observations WHERE company_id = ? AND verification_status = 'TRUE' LIMIT 3",
        (company_id,),
    )
    brief = store.query_one(
        "SELECT summary, recommended_next_action FROM ai_research_briefs WHERE company_id = ? ORDER BY created_at DESC LIMIT 1",
        (company_id,),
    )
    if not company:
        return ""
    sig_names = ", ".join(s["category"] for s in signals) or "None"
    ev_summary = signals[0]["evidence_excerpt"][:180] if signals else "No excerpt"
    next_action = brief["recommended_next_action"] if brief else "Review Account 360 and assign owner."
    return (
        f"*ComplianceRadar Hot Account Alert: {company['name']}* ({company['normalized_domain']})\n"
        f"• *GTM Score*: {score['gtm_intent_score'] if score else 0} ({score['priority_tier'] if score else 'N/A'})\n"
        f"• *Buying Signals*: {sig_names}\n"
        f"• *Evidence*: {ev_summary}\n"
        f"• *Next Action*: {next_action}\n"
        f"• *Dashboard*: {get_settings().frontend_url}/accounts/{company_id}"
    )
