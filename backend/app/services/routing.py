from __future__ import annotations

import json
from typing import Any, Dict, List

from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso
from app.services.discovery import create_or_get_company


def ingest_inbound_lead(
    store: SQLiteStore,
    *,
    email: str,
    full_name: str = "",
    company_name: str = "",
    domain: str = "",
    source: str = "webhook",
    notes: str = "",
) -> Dict[str, Any]:
    inferred_domain = domain.strip()
    if not inferred_domain and "@" in email:
        inferred_domain = email.split("@", 1)[1].strip()

    company_id = None
    lead_score = 0.0
    if inferred_domain and "." in inferred_domain:
        try:
            comp, _ = create_or_get_company(
                store,
                name=company_name or inferred_domain,
                domain=inferred_domain,
                source_name=f"inbound_{source}",
            )
            company_id = comp["id"]
            sc = store.query_one("SELECT gtm_intent_score FROM account_scores WHERE company_id = ?", (company_id,))
            if sc:
                lead_score = float(sc["gtm_intent_score"])
        except ValueError:
            pass

    lead_id = new_uuid_str()
    now = utcnow_iso()
    store.execute(
        """
        INSERT INTO lead_records
        (id, company_id, email, full_name, company_name, domain, source, qualification_status, lead_score, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'new', ?, ?, ?)
        """,
        (lead_id, company_id, email.strip().lower(), full_name, company_name, inferred_domain, source, lead_score, notes, now),
    )

    if company_id:
        evaluate_routing_for_company(store, company_id)

    row = store.query_one("SELECT * FROM lead_records WHERE id = ?", (lead_id,))
    assert row is not None
    return row


def evaluate_routing_for_company(store: SQLiteStore, company_id: str) -> List[Dict[str, Any]]:
    score = store.query_one("SELECT * FROM account_scores WHERE company_id = ?", (company_id,))
    if not score:
        return []
    true_sigs = store.query_all(
        "SELECT id FROM signal_observations WHERE company_id = ? AND verification_status = 'TRUE'",
        (company_id,),
    )
    rules = store.query_all("SELECT * FROM routing_rules WHERE is_enabled = 1")
    triggered: List[Dict[str, Any]] = []

    for rule in rules:
        if float(score["gtm_intent_score"]) < float(rule["min_gtm_score"]):
            continue
        if rule["require_qualifying_signal"] and not true_sigs:
            continue

        # Update leads for this company
        store.execute(
            "UPDATE lead_records SET assigned_owner = ?, qualification_status = 'qualified' WHERE company_id = ? AND qualification_status = 'new'",
            (rule["assign_owner_email"], company_id),
        )
        # Create human approval record for CRM sync if requested
        if rule["prepare_crm_sync"]:
            existing_app = store.query_one(
                "SELECT id FROM approval_records WHERE company_id = ? AND action_type = 'hubspot_crm_sync' AND status = 'pending'",
                (company_id,),
            )
            if not existing_app:
                store.execute(
                    """
                    INSERT INTO approval_records
                    (id, company_id, action_type, proposed_payload_json, status, requested_by, created_at)
                    VALUES (?, ?, 'hubspot_crm_sync', ?, 'pending', 'routing_engine', ?)
                    """,
                    (
                        new_uuid_str(),
                        company_id,
                        json.dumps({"rule_name": rule["name"], "assign_owner": rule["assign_owner_email"], "gtm_score": score["gtm_intent_score"]}),
                        utcnow_iso(),
                    ),
                )
        triggered.append({"rule_id": rule["id"], "rule_name": rule["name"], "owner": rule["assign_owner_email"]})
    return triggered


def generate_sales_assistant_draft(store: SQLiteStore, company_id: str) -> Dict[str, Any]:
    company = store.query_one("SELECT * FROM companies WHERE id = ?", (company_id,))
    if not company:
        raise ValueError(f"Company '{company_id}' not found.")
    score = store.query_one("SELECT * FROM account_scores WHERE company_id = ?", (company_id,))
    signals = store.query_all(
        "SELECT category, evidence_excerpt, source_url FROM signal_observations WHERE company_id = ? AND verification_status = 'TRUE' LIMIT 3",
        (company_id,),
    )
    contacts = store.query_all(
        "SELECT full_name, job_title, buying_committee_role FROM contacts WHERE company_id = ? LIMIT 3",
        (company_id,),
    )
    sig_line = ", ".join(s["category"].replace("_", " ") for s in signals) or "recent public security posture updates"
    contact_name = contacts[0]["full_name"] if contacts else "Security Team"

    outreach = (
        f"Subject: Security & compliance readiness at {company['name']}\n\n"
        f"Hi {contact_name},\n\n"
        f"We noticed {company['name']}'s recent {sig_line}. "
        f"Teams at this stage often look to streamline security governance and vendor readiness without adding manual overhead.\n\n"
        f"Would you be open to a brief 15-minute conversation this week to compare notes?\n\n"
        f"[Requires human review and authorized email integration before sending]"
    )
    meeting_prep = (
        f"Account: {company['name']} ({company['normalized_domain']})\n"
        f"GTM Score: {score['gtm_intent_score'] if score else 0} ({score['priority_tier'] if score else 'Insufficient Data'})\n"
        f"Verified Signals ({len(signals)}): {sig_line}\n"
        f"Key Contacts: {', '.join(c['full_name'] + ' (' + c['job_title'] + ')' for c in contacts) or 'None identified yet'}"
    )

    rec_id = new_uuid_str()
    store.execute(
        """
        INSERT INTO sales_recommendations
        (id, company_id, recommended_action, priority, outreach_draft, meeting_prep, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'pending_approval', ?)
        """,
        (
            rec_id,
            company_id,
            f"Review outreach draft and initiate contact for {company['name']}",
            "high" if (score and float(score["gtm_intent_score"]) >= 75) else "medium",
            outreach,
            meeting_prep,
            utcnow_iso(),
        ),
    )
    row = store.query_one("SELECT * FROM sales_recommendations WHERE id = ?", (rec_id,))
    assert row is not None
    return row
