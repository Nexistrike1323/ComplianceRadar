from __future__ import annotations

import json
from typing import Any, Dict

from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso
from app.services.ai_research import generate_account_research_brief
from app.services.discovery import add_evidence_document, create_or_get_company
from app.services.scoring_engine import score_company
from app.services.signal_engine import detect_and_store_signals_for_evidence


def seed_demo_data(store: SQLiteStore) -> Dict[str, Any]:
    """
    Populates clearly labeled Demo Mode accounts (is_demo=1) for initial exploration.
    Every demo record is explicitly flagged and can be wiped via reset_demo_data().
    """
    demo_accounts = [
        {
            "name": "AegisPay Systems [DEMO]",
            "domain": "aegispay-demo.example",
            "industry": "FinTech & Payments",
            "geography": "United States",
            "employee_range": "250-500",
            "description": "Cloud payment infrastructure provider.",
            "evidence": [
                (
                    "https://aegispay-demo.example/careers/appsec",
                    "Careers - Application Security Engineer",
                    "We are looking for an Application Security Engineer and a Cloud Security Engineer to lead our SOC 2 Type II implementation and security governance modernization.",
                ),
                (
                    "https://aegispay-demo.example/news/series-b",
                    "Series B Funding Announcement",
                    "AegisPay Systems raised $42M in Series B funding to accelerate expanding into Europe and launching our enterprise treasury platform.",
                ),
            ],
            "contact": ("Elena Vance", "VP of Information Security", "Security", "VP", "Security Decision Maker"),
        },
        {
            "name": "Northstar HealthCloud [DEMO]",
            "domain": "northstarhealth-demo.example",
            "industry": "Healthcare SaaS",
            "geography": "Canada",
            "employee_range": "500-1000",
            "description": "Interoperable EHR cloud platform.",
            "evidence": [
                (
                    "https://northstarhealth-demo.example/procurement/rfp-2026",
                    "Public Security Platform RFP",
                    "Northstar HealthCloud has issued a public RFP #2026-14 for security platform procurement and evaluating security vendors for ISO 27001 certification project.",
                ),
            ],
            "contact": ("Marcus Chen", "Chief Information Security Officer", "Security", "C-Level", "Economic Buyer"),
        },
        {
            "name": "Kestrel Logistics AI [DEMO]",
            "domain": "kestrellogistics-demo.example",
            "industry": "Supply Chain Software",
            "geography": "United Kingdom",
            "employee_range": "100-250",
            "description": "Freight visibility and routing SaaS.",
            "evidence": [
                (
                    "https://kestrellogistics-demo.example/blog/expansion",
                    "EMEA Expansion Update",
                    "Kestrel Logistics AI is expanding into Germany and opening new headquarters in Berlin.",
                ),
            ],
            "contact": ("Priya Nair", "Head of Platform Engineering", "Engineering", "Director", "Technical Buyer"),
        },
        {
            "name": "Vanguard Retail Tech [DEMO]",
            "domain": "vanguardretail-demo.example",
            "industry": "E-Commerce Infrastructure",
            "geography": "United States",
            "employee_range": "50-100",
            "description": "Headless commerce API.",
            "evidence": [
                (
                    "https://vanguardretail-demo.example/careers",
                    "General Careers Page",
                    "Join our team and view all open positions across marketing and customer success.",
                ),
            ],
            "contact": ("Jordan Lee", "IT Operations Manager", "IT", "Manager", "Influencer"),
        },
    ]

    created_companies = 0
    for item in demo_accounts:
        comp, created = create_or_get_company(
            store,
            name=item["name"],
            domain=item["domain"],
            industry=item["industry"],
            geography=item["geography"],
            employee_range=item["employee_range"],
            description=item["description"],
            source_name="demo_seed",
            is_demo=True,
        )
        if created:
            created_companies += 1
        cid = comp["id"]
        store.execute("UPDATE companies SET enrichment_status = 'enriched' WHERE id = ?", (cid,))

        c_name, c_title, c_dept, c_sen, c_role = item["contact"]
        existing_c = store.query_one("SELECT id FROM contacts WHERE company_id = ? AND full_name = ?", (cid, c_name))
        if not existing_c:
            contact_id = new_uuid_str()
            store.execute(
                """
                INSERT INTO contacts
                (id, company_id, full_name, job_title, department, seniority, data_source, verification_status, buying_committee_role, is_demo, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'demo_seed', 'inferred_role', ?, 1, ?)
                """,
                (contact_id, cid, c_name, c_title, c_dept, c_sen, c_role, utcnow_iso()),
            )
            store.execute(
                """
                INSERT OR IGNORE INTO buying_committees (id, company_id, contact_id, role_type, confidence, rationale, created_at)
                VALUES (?, ?, ?, ?, 0.75, 'Demo buying committee mapping', ?)
                """,
                (new_uuid_str(), cid, contact_id, c_role, utcnow_iso()),
            )

        for url, title, text in item["evidence"]:
            doc = add_evidence_document(
                store,
                company_id=cid,
                source_url=url,
                title=title,
                text=text,
                source_credibility=0.85,
                is_demo=True,
            )
            detect_and_store_signals_for_evidence(store, company_id=cid, evidence_id=doc["id"])

        score_company(store, cid)
        existing_brief = store.query_one("SELECT id FROM ai_research_briefs WHERE company_id = ?", (cid,))
        if not existing_brief:
            generate_account_research_brief(store, cid, allow_deterministic_fallback=True)

    # Seed a default routing rule if none exists
    existing_rule = store.query_one("SELECT id FROM routing_rules LIMIT 1")
    if not existing_rule:
        store.execute(
            """
            INSERT INTO routing_rules (id, name, min_gtm_score, require_qualifying_signal, assign_owner_email, notify_slack, prepare_crm_sync, is_enabled, created_at)
            VALUES (?, 'Hot Security Accounts -> Enterprise AE', 70.0, 1, 'ae-team@company.local', 1, 1, 1, ?)
            """,
            (new_uuid_str(), utcnow_iso()),
        )

    return {"status": "seeded", "demo_companies_created": created_companies}


def reset_demo_data(store: SQLiteStore) -> Dict[str, Any]:
    deleted = store.execute("DELETE FROM companies WHERE is_demo = 1")
    return {"status": "reset", "demo_companies_deleted": deleted}
