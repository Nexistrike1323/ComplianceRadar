from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso

SIGNAL_CATEGORIES = [
    "security_hiring",
    "vendor_evaluation",
    "funding_growth",
    "compliance_initiative",
    "market_expansion",
    "security_incident",
]

# Deterministic patterns requiring concrete context (never weak single-word matches)
_SECURITY_HIRING_RE = re.compile(
    r"(?:hiring|open role|job opening|we are looking for|apply now|careers?.{0,40})\b.{0,80}?"
    r"(Application Security Engineer|Product Security Engineer|Cloud Security Engineer|"
    r"Security Architect|SOC Engineer|Security Operations Engineer|CISO|Head of Security|VP of Security)",
    re.IGNORECASE,
)
_GENERIC_CAREERS_RE = re.compile(r"join our team|view all open positions|explore careers", re.IGNORECASE)

_VENDOR_EVAL_RE = re.compile(
    r"(Request for Proposal|public RFP|vendor evaluation|security platform procurement|"
    r"evaluating security vendors|replacing legacy SIEM|vendor selection process|RFP #\d+)",
    re.IGNORECASE,
)

_FUNDING_GROWTH_RE = re.compile(
    r"(raised \$\d+(?:\.\d+)?[MB]|Series [A-F] funding|closed \$\d+(?:\.\d+)?\s*(?:million|billion)|"
    r"acquired by|strategic acquisition of|announced \$\d+[MB] investment)",
    re.IGNORECASE,
)

_COMPLIANCE_INITIATIVE_RE = re.compile(
    r"(SOC 2 Type (?:I|II) (?:implementation|audit|readiness|certification)|"
    r"ISO 27001 (?:implementation|certification project|readiness)|"
    r"security governance modernization|FedRAMP authorization initiative|"
    r"hiring .{0,30}Compliance (?:Lead|Manager|Engineer))",
    re.IGNORECASE,
)

_MARKET_EXPANSION_RE = re.compile(
    r"(expanding into (?:Europe|EMEA|APAC|North America|Latin America|UK|Germany|India)|"
    r"launched new .{0,40}?(?:region|product line|enterprise platform)|"
    r"opening new headquarters in)",
    re.IGNORECASE,
)

_SECURITY_INCIDENT_RE = re.compile(
    r"(security incident disclosure|unauthorized access to customer|data breach notification|"
    r"8-K cybersecurity incident|ransomware incident reported)",
    re.IGNORECASE,
)


def classify_evidence_text(
    text: str,
    source_url: str = "",
    source_credibility: float = 0.75,
) -> List[Dict[str, Any]]:
    """
    Deterministic 6-category GTM signal classifier.
    Returns explicit TRUE / FALSE / UNKNOWN classifications with rationale.
    """
    clean = re.sub(r"\s+", " ", text or "").strip()
    if len(clean) < 25:
        return [
            {
                "category": "vendor_evaluation",
                "verification_status": "UNKNOWN",
                "confidence": 0.0,
                "excerpt": clean,
                "rationale": "Evidence text too short (<25 chars) to classify reliably.",
            }
        ]

    detections: List[Dict[str, Any]] = []

    # 1. Security Hiring
    m_hire = _SECURITY_HIRING_RE.search(clean)
    if m_hire:
        detections.append({
            "category": "security_hiring",
            "verification_status": "TRUE",
            "confidence": round(min(0.95, 0.78 * source_credibility + 0.2), 2),
            "excerpt": _extract_window(clean, m_hire.start(), m_hire.end()),
            "rationale": f"Detected explicit security role hiring evidence: '{m_hire.group(1)}'.",
        })
    elif _GENERIC_CAREERS_RE.search(clean) and "security" in clean.lower():
        detections.append({
            "category": "security_hiring",
            "verification_status": "FALSE",
            "confidence": 0.25,
            "excerpt": clean[:240],
            "rationale": "Generic careers page mention without a specific qualifying security role opening.",
        })

    # 2. Vendor Evaluation
    m_vend = _VENDOR_EVAL_RE.search(clean)
    if m_vend:
        detections.append({
            "category": "vendor_evaluation",
            "verification_status": "TRUE",
            "confidence": round(min(0.96, 0.82 * source_credibility + 0.18), 2),
            "excerpt": _extract_window(clean, m_vend.start(), m_vend.end()),
            "rationale": f"Detected explicit procurement/vendor evaluation trigger: '{m_vend.group(1)}'.",
        })

    # 3. Funding and Growth
    m_fund = _FUNDING_GROWTH_RE.search(clean)
    if m_fund:
        detections.append({
            "category": "funding_growth",
            "verification_status": "TRUE",
            "confidence": round(min(0.94, 0.80 * source_credibility + 0.16), 2),
            "excerpt": _extract_window(clean, m_fund.start(), m_fund.end()),
            "rationale": f"Detected verified funding/growth announcement: '{m_fund.group(1)}'.",
        })

    # 4. Compliance Initiative
    m_comp = _COMPLIANCE_INITIATIVE_RE.search(clean)
    if m_comp:
        detections.append({
            "category": "compliance_initiative",
            "verification_status": "TRUE",
            "confidence": round(min(0.93, 0.78 * source_credibility + 0.18), 2),
            "excerpt": _extract_window(clean, m_comp.start(), m_comp.end()),
            "rationale": f"Detected active compliance/governance initiative: '{m_comp.group(1)}'.",
        })

    # 5. Market Expansion
    m_exp = _MARKET_EXPANSION_RE.search(clean)
    if m_exp:
        detections.append({
            "category": "market_expansion",
            "verification_status": "TRUE",
            "confidence": round(min(0.90, 0.75 * source_credibility + 0.16), 2),
            "excerpt": _extract_window(clean, m_exp.start(), m_exp.end()),
            "rationale": f"Detected market/regional expansion evidence: '{m_exp.group(1)}'.",
        })

    # 6. Security Incident (risk context / potential trigger, NOT automatic purchase intent)
    m_inc = _SECURITY_INCIDENT_RE.search(clean)
    if m_inc:
        detections.append({
            "category": "security_incident",
            "verification_status": "TRUE",
            "confidence": round(min(0.92, 0.80 * source_credibility + 0.14), 2),
            "excerpt": _extract_window(clean, m_inc.start(), m_inc.end()),
            "rationale": (
                f"Detected public security incident disclosure ('{m_inc.group(1)}'). "
                "Treated as risk context / potential trigger, not guaranteed purchase intent."
            ),
        })

    if not detections:
        detections.append({
            "category": "vendor_evaluation",
            "verification_status": "UNKNOWN",
            "confidence": 0.0,
            "excerpt": clean[:240],
            "rationale": "Insufficient concrete evidence for any of the 6 GTM buying signal categories.",
        })

    return detections


def _extract_window(text: str, start: int, end: int, pad: int = 90) -> str:
    lo = max(0, start - pad)
    hi = min(len(text), end + pad)
    return text[lo:hi].strip()


def detect_and_store_signals_for_evidence(
    store: SQLiteStore,
    *,
    company_id: str,
    evidence_id: str,
) -> List[Dict[str, Any]]:
    doc = store.query_one("SELECT * FROM evidence_documents WHERE id = ?", (evidence_id,))
    if not doc:
        raise ValueError(f"Evidence document '{evidence_id}' not found.")

    text = doc.get("raw_text") or doc.get("excerpt") or ""
    cred = float(doc.get("source_credibility") or 0.75)
    detections = classify_evidence_text(text, doc["source_url"], cred)

    now_dt = datetime.now(timezone.utc)
    now = now_dt.isoformat()
    expires = (now_dt + timedelta(days=90)).isoformat()
    stored: List[Dict[str, Any]] = []

    for det in detections:
        dedupe_basis = f"{company_id}|{det['category']}|{det['verification_status']}|{det['excerpt'][:160].lower()}"
        dedupe_key = hashlib.sha256(dedupe_basis.encode("utf-8")).hexdigest()

        existing = store.query_one("SELECT * FROM signal_observations WHERE dedupe_key = ?", (dedupe_key,))
        if existing:
            store.execute(
                "UPDATE signal_observations SET last_observed_at = ? WHERE id = ?",
                (now, existing["id"]),
            )
            stored.append(existing)
            continue

        sig_id = new_uuid_str()
        store.execute(
            """
            INSERT INTO signal_observations
            (id, company_id, evidence_id, category, source_url, evidence_excerpt, detection_method,
             confidence, source_credibility, classification_rationale, verification_status,
             dedupe_key, is_demo, first_observed_at, last_observed_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, 'deterministic_rule', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sig_id,
                company_id,
                evidence_id,
                det["category"],
                doc["source_url"],
                det["excerpt"],
                det["confidence"],
                cred,
                det["rationale"],
                det["verification_status"],
                dedupe_key,
                int(doc.get("is_demo", 0)),
                now,
                now,
                expires,
            ),
        )
        row = store.query_one("SELECT * FROM signal_observations WHERE id = ?", (sig_id,))
        if row:
            stored.append(row)

    return stored
