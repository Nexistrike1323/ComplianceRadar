from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Dict, Optional

import httpx

from app.core.config import get_settings
from app.core.logging_config import record_api_debug
from app.core.security import decrypt_secret
from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso

_TRANSIENT_STATUSES = {429, 502, 503, 504}

_HUBSPOT_INDUSTRY_MAP = {
    "cybersecurity": "COMPUTER_NETWORK_SECURITY",
    "security": "COMPUTER_NETWORK_SECURITY",
    "saas": "COMPUTER_SOFTWARE",
    "software": "COMPUTER_SOFTWARE",
    "fintech": "FINANCIAL_SERVICES",
    "healthcare": "HOSPITAL_HEALTH_CARE",
    "it": "INFORMATION_TECHNOLOGY_AND_SERVICES",
}


def _map_hubspot_industry(raw: str) -> str:
    val = (raw or "").strip()
    if not val or val == "Unknown":
        return ""
    low = val.lower()
    for k, enum_val in _HUBSPOT_INDUSTRY_MAP.items():
        if k in low:
            return enum_val
    return val if val.isupper() and "_" in val else ""


def _get_hubspot_creds(store: SQLiteStore) -> Dict[str, Any]:
    settings = get_settings()
    row = store.query_one("SELECT * FROM integration_configs WHERE provider = 'hubspot'")
    cfg = json.loads(row["config_json"]) if row else {}
    secret = ""
    if row and row.get("encrypted_secret"):
        secret = decrypt_secret(row["encrypted_secret"])
    elif settings.hubspot_service_key:
        secret = settings.hubspot_service_key
    return {
        "api_key": secret,
        "base_url": (cfg.get("base_url") or settings.hubspot_base_url).rstrip("/"),
        "dry_run": bool(cfg.get("dry_run", True)),
    }


def test_hubspot_connection(
    store: SQLiteStore,
    *,
    client: Optional[httpx.Client] = None,
) -> Dict[str, Any]:
    creds = _get_hubspot_creds(store)
    if not creds["api_key"]:
        return {"ok": False, "status": "disconnected", "error": "HUBSPOT_SERVICE_KEY is not configured."}

    url = f"{creds['base_url']}/crm/v3/objects/companies?limit=1"
    owns = client is None
    http_client = client or httpx.Client(timeout=15.0)
    start = time.monotonic()
    try:
        resp = http_client.get(url, headers={"Authorization": f"Bearer {creds['api_key']}"})
        dur = int((time.monotonic() - start) * 1000)
        record_api_debug({
            "endpoint": url,
            "method": "GET",
            "status_code": resp.status_code,
            "duration_ms": dur,
            "provider": "hubspot",
        })
        if resp.status_code == 200:
            store.execute(
                "UPDATE integration_configs SET status = 'connected', last_tested_at = ?, last_error = NULL WHERE provider = 'hubspot'",
                (utcnow_iso(),),
            )
            return {"ok": True, "status": "connected"}
        err = f"HubSpot returned HTTP {resp.status_code}"
        store.execute(
            "UPDATE integration_configs SET status = 'invalid_credentials', last_tested_at = ?, last_error = ? WHERE provider = 'hubspot'",
            (utcnow_iso(), err),
        )
        return {"ok": False, "status": "invalid_credentials", "error": err}
    except Exception as exc:
        return {"ok": False, "status": "error", "error": str(exc)}
    finally:
        if owns:
            http_client.close()


def sync_company_to_hubspot(
    store: SQLiteStore,
    company_id: str,
    *,
    dry_run: Optional[bool] = None,
    client: Optional[httpx.Client] = None,
    max_retries: int = 2,
) -> Dict[str, Any]:
    company = store.query_one("SELECT * FROM companies WHERE id = ?", (company_id,))
    if not company:
        raise ValueError(f"Company '{company_id}' not found.")

    score = store.query_one("SELECT * FROM account_scores WHERE company_id = ?", (company_id,))
    signals = store.query_all(
        "SELECT category FROM signal_observations WHERE company_id = ? AND verification_status = 'TRUE'",
        (company_id,),
    )
    brief = store.query_one(
        "SELECT summary, recommended_next_action, created_at FROM ai_research_briefs WHERE company_id = ? ORDER BY created_at DESC LIMIT 1",
        (company_id,),
    )

    creds = _get_hubspot_creds(store)
    is_dry_run = creds["dry_run"] if dry_run is None else dry_run

    properties = {
        "name": company["name"],
        "domain": company["normalized_domain"],
        "industry": _map_hubspot_industry(company["industry"]),
        "gtm_intent_score": score["gtm_intent_score"] if score else 0.0,
        "gtm_priority_tier": score["priority_tier"] if score else "Insufficient Data",
        "latest_buying_signals": ", ".join(sorted({s["category"] for s in signals})),
        "last_scoring_date": score["scored_at"] if score else "",
        "last_research_date": brief["created_at"] if brief else "",
        "ai_research_summary": (brief["summary"][:500] if brief else ""),
        "recommended_next_action": (brief["recommended_next_action"][:300] if brief else ""),
    }
    idempotency_basis = f"{company_id}|{json.dumps(properties, sort_keys=True)}|{is_dry_run}"
    idempotency_key = hashlib.sha256(idempotency_basis.encode("utf-8")).hexdigest()

    existing = store.query_one("SELECT * FROM crm_sync_records WHERE idempotency_key = ?", (idempotency_key,))
    if existing and existing["status"] in ("synced", "dry_run_ok"):
        return existing

    sync_id = existing["id"] if existing else new_uuid_str()
    now = utcnow_iso()

    def _save_sync(
        status_val: str,
        *,
        dry: int,
        ext: Optional[str] = None,
        resp_data: Optional[Dict[str, Any]] = None,
        err_msg: Optional[str] = None,
        retries: int = 0,
    ) -> Dict[str, Any]:
        if existing:
            store.execute(
                """
                UPDATE crm_sync_records
                SET external_id = ?, dry_run = ?, status = ?, payload_json = ?, response_json = ?, error_message = ?, retry_count = ?, synced_at = ?
                WHERE id = ?
                """,
                (ext, dry, status_val, json.dumps(properties), json.dumps(resp_data or {}), err_msg, retries, utcnow_iso(), sync_id),
            )
        else:
            store.execute(
                """
                INSERT INTO crm_sync_records
                (id, company_id, provider, external_id, idempotency_key, dry_run, status, payload_json, response_json, error_message, retry_count, synced_at)
                VALUES (?, ?, 'hubspot', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (sync_id, company_id, ext, idempotency_key, dry, status_val, json.dumps(properties), json.dumps(resp_data or {}), err_msg, retries, utcnow_iso()),
            )
        row = store.query_one("SELECT * FROM crm_sync_records WHERE id = ?", (sync_id,))
        assert row is not None
        return row

    if is_dry_run:
        return _save_sync("dry_run_ok", dry=1, ext=company.get("hubspot_company_id"), resp_data={"dry_run": True})

    if not creds["api_key"]:
        return _save_sync("failed", dry=0, err_msg="HUBSPOT_SERVICE_KEY not configured")

    owns = client is None
    http_client = client or httpx.Client(timeout=15.0)
    headers = {"Authorization": f"Bearer {creds['api_key']}", "Content-Type": "application/json"}
    retries_used = 0
    last_err: Optional[str] = None
    ext_id = company.get("hubspot_company_id")

    try:
        # Lookup existing by domain if no external_id
        if not ext_id:
            search_url = f"{creds['base_url']}/crm/v3/objects/companies/search"
            s_resp = http_client.post(
                search_url,
                headers=headers,
                json={"filterGroups": [{"filters": [{"propertyName": "domain", "operator": "EQ", "value": company["normalized_domain"]}]}]},
            )
            if s_resp.status_code == 200:
                results = s_resp.json().get("results", [])
                if results:
                    ext_id = str(results[0]["id"])

        for attempt in range(max_retries + 1):
            if ext_id:
                url = f"{creds['base_url']}/crm/v3/objects/companies/{ext_id}"
                resp = http_client.patch(url, headers=headers, json={"properties": properties})
                method = "PATCH"
            else:
                url = f"{creds['base_url']}/crm/v3/objects/companies"
                resp = http_client.post(url, headers=headers, json={"properties": properties})
                method = "POST"

            record_api_debug({
                "endpoint": url,
                "method": method,
                "status_code": resp.status_code,
                "provider": "hubspot",
                "retry_attempt": attempt,
            })

            if resp.status_code == 400 and ("PROPERTY_DOESNT_EXIST" in resp.text or "Property values were not valid" in resp.text):
                std_props = {
                    "name": properties["name"],
                    "domain": properties["domain"],
                    "description": (
                        f"GTM Score: {properties['gtm_intent_score']} ({properties['gtm_priority_tier']}) | "
                        f"Signals: {properties['latest_buying_signals'] or 'None'} | {properties['ai_research_summary']}"
                    )[:1000],
                }
                resp = http_client.patch(url, headers=headers, json={"properties": std_props}) if ext_id else http_client.post(url, headers=headers, json={"properties": std_props})

            if resp.status_code in (200, 201):
                resp_data = resp.json()
                ext_id = str(resp_data.get("id") or ext_id or "")
                if ext_id:
                    store.execute("UPDATE companies SET hubspot_company_id = ? WHERE id = ?", (ext_id, company_id))
                return _save_sync("synced", dry=0, ext=ext_id, resp_data=resp_data, retries=retries_used)

            if resp.status_code in _TRANSIENT_STATUSES and attempt < max_retries:
                retries_used += 1
                retry_after = float(resp.headers.get("Retry-After", "0.2"))
                time.sleep(min(2.0, retry_after))
                continue

            # Permanent failure or retries exhausted
            last_err = f"HubSpot HTTP {resp.status_code}: {resp.text[:300]}"
            break
    except Exception as exc:
        last_err = str(exc)
    finally:
        if owns:
            http_client.close()

    return _save_sync("failed", dry=0, ext=ext_id, err_msg=last_err, retries=retries_used)