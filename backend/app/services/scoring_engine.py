from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso

DEFAULT_WEIGHTS: Dict[str, float] = {
    "security_hiring": 25.0,
    "vendor_evaluation": 25.0,
    "compliance_initiative": 20.0,
    "funding_growth": 15.0,
    "market_expansion": 10.0,
    "security_incident": 5.0,
    "hot_threshold": 75.0,
    "warm_threshold": 45.0,
}


def get_scoring_weights(store: SQLiteStore) -> Dict[str, float]:
    row = store.query_one("SELECT config_json FROM integration_configs WHERE provider = 'scoring_weights'")
    if not row:
        return dict(DEFAULT_WEIGHTS)
    try:
        cfg = json.loads(row["config_json"] or "{}")
        merged = dict(DEFAULT_WEIGHTS)
        for k, v in cfg.items():
            merged[k] = float(v)
        return merged
    except Exception:
        return dict(DEFAULT_WEIGHTS)


def _freshness_factor(iso_ts: Optional[str]) -> float:
    if not iso_ts:
        return 0.5
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        age_days = max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 86400.0)
        if age_days <= 14:
            return 1.0
        if age_days >= 90:
            return 0.25
        return round(1.0 - 0.75 * ((age_days - 14.0) / 76.0), 3)
    except Exception:
        return 0.5


def score_company(store: SQLiteStore, company_id: str) -> Dict[str, Any]:
    """
    Deterministic, explainable GTM scoring engine.
    AI models never generate final scores.
    """
    company = store.query_one("SELECT * FROM companies WHERE id = ?", (company_id,))
    if not company:
        raise ValueError(f"Company '{company_id}' not found.")

    weights = get_scoring_weights(store)
    signals = store.query_all(
        "SELECT * FROM signal_observations WHERE company_id = ? ORDER BY last_observed_at DESC",
        (company_id,),
    )
    contacts = store.query_all("SELECT id FROM contacts WHERE company_id = ?", (company_id,))
    evidence_docs = store.query_all("SELECT id FROM evidence_documents WHERE company_id = ?", (company_id,))

    # Data quality score (0-100)
    dq_points = 0.0
    dq_factors: List[str] = []
    if company.get("normalized_domain"):
        dq_points += 25.0
        dq_factors.append("normalized_domain (+25)")
    if company.get("industry") and company["industry"] != "Unknown":
        dq_points += 20.0
        dq_factors.append("industry_classified (+20)")
    if company.get("geography") and company["geography"] != "Unknown":
        dq_points += 15.0
        dq_factors.append("geography_classified (+15)")
    if company.get("enrichment_status") == "enriched":
        dq_points += 15.0
        dq_factors.append("enrichment_completed (+15)")
    if len(contacts) > 0:
        dq_points += 15.0
        dq_factors.append(f"contacts_present:{len(contacts)} (+15)")
    if len(evidence_docs) > 0:
        dq_points += 10.0
        dq_factors.append(f"evidence_docs:{len(evidence_docs)} (+10)")

    true_signals = [s for s in signals if s["verification_status"] == "TRUE"]
    false_signals = [s for s in signals if s["verification_status"] == "FALSE"]
    unknown_signals = [s for s in signals if s["verification_status"] == "UNKNOWN"]

    if not signals and dq_points < 40:
        tier = "Insufficient Data"
        explanation = {
            "reason": "No verified signals and insufficient enriched company profile data.",
            "category_contributions": {},
            "data_quality_factors": dq_factors,
            "true_signal_count": 0,
            "false_signal_count": 0,
            "unknown_signal_count": 0,
        }
        return _persist_score(store, company_id, 0.0, 0.0, 0.0, dq_points, tier, explanation)

    # Group TRUE signals by category to prevent duplicate evidence inflation
    category_contributions: Dict[str, Any] = {}
    raw_signal_score = 0.0
    freshness_values: List[float] = []
    confidence_values: List[float] = []

    for cat in [
        "security_hiring",
        "vendor_evaluation",
        "compliance_initiative",
        "funding_growth",
        "market_expansion",
        "security_incident",
    ]:
        cat_sigs = [s for s in true_signals if s["category"] == cat]
        if not cat_sigs:
            continue
        # Best signal in category drives primary weight; additional distinct signals add small diminishing bonus (max 1.15x)
        cat_sigs_sorted = sorted(cat_sigs, key=lambda x: float(x["confidence"]), reverse=True)
        top = cat_sigs_sorted[0]
        freshness = _freshness_factor(top.get("last_observed_at"))
        credibility = float(top.get("source_credibility") or 0.75)
        conf = float(top.get("confidence") or 0.7)
        freshness_values.append(freshness)
        confidence_values.append(conf)

        base_w = float(weights.get(cat, 10.0))
        multi_bonus = min(1.15, 1.0 + 0.075 * (len(cat_sigs_sorted) - 1))
        contribution = round(base_w * conf * credibility * freshness * multi_bonus, 2)
        raw_signal_score += contribution
        category_contributions[cat] = {
            "weight": base_w,
            "signal_count": len(cat_sigs_sorted),
            "confidence": conf,
            "credibility": credibility,
            "freshness": freshness,
            "contribution": contribution,
        }

    # Add up to 15 points from data quality readiness; cap total at 100
    dq_bonus = round(dq_points * 0.15, 2)
    # Conflicting FALSE signals apply a mild verification penalty (-3 each, max -10)
    conflict_penalty = min(10.0, len(false_signals) * 3.0)
    final_score = round(max(0.0, min(100.0, raw_signal_score + dq_bonus - conflict_penalty)), 2)

    avg_conf = round((sum(confidence_values) / len(confidence_values)) * 100.0, 1) if confidence_values else 0.0
    avg_fresh = round((sum(freshness_values) / len(freshness_values)) * 100.0, 1) if freshness_values else 0.0

    hot_th = float(weights.get("hot_threshold", 75.0))
    warm_th = float(weights.get("warm_threshold", 45.0))

    if len(true_signals) == 0 and dq_points < 55:
        tier = "Insufficient Data"
    elif final_score >= hot_th:
        tier = "Hot"
    elif final_score >= warm_th:
        tier = "Warm"
    else:
        tier = "Cold"

    explanation = {
        "category_contributions": category_contributions,
        "data_quality_factors": dq_factors,
        "data_quality_bonus": dq_bonus,
        "conflict_penalty": conflict_penalty,
        "true_signal_count": len(true_signals),
        "false_signal_count": len(false_signals),
        "unknown_signal_count": len(unknown_signals),
        "thresholds": {"hot": hot_th, "warm": warm_th},
    }
    return _persist_score(store, company_id, final_score, avg_conf, avg_fresh, dq_points, tier, explanation)


def _persist_score(
    store: SQLiteStore,
    company_id: str,
    gtm_intent_score: float,
    confidence_score: float,
    signal_freshness_score: float,
    data_quality_score: float,
    priority_tier: str,
    explanation: Dict[str, Any],
) -> Dict[str, Any]:
    now = utcnow_iso()
    exp_json = json.dumps(explanation)
    existing = store.query_one("SELECT id FROM account_scores WHERE company_id = ?", (company_id,))
    if existing:
        store.execute(
            """
            UPDATE account_scores
            SET gtm_intent_score = ?, confidence_score = ?, signal_freshness_score = ?,
                data_quality_score = ?, priority_tier = ?, explanation_json = ?, scored_at = ?
            WHERE company_id = ?
            """,
            (gtm_intent_score, confidence_score, signal_freshness_score, data_quality_score, priority_tier, exp_json, now, company_id),
        )
    else:
        store.execute(
            """
            INSERT INTO account_scores
            (id, company_id, gtm_intent_score, confidence_score, signal_freshness_score,
             data_quality_score, priority_tier, explanation_json, scored_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (new_uuid_str(), company_id, gtm_intent_score, confidence_score, signal_freshness_score, data_quality_score, priority_tier, exp_json, now),
        )

    store.execute(
        """
        INSERT INTO score_history (id, company_id, gtm_intent_score, priority_tier, explanation_json, recorded_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (new_uuid_str(), company_id, gtm_intent_score, priority_tier, exp_json, now),
    )
    row = store.query_one("SELECT * FROM account_scores WHERE company_id = ?", (company_id,))
    assert row is not None
    return row
