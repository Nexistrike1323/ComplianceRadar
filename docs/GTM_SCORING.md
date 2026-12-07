# GTM Scoring Engine

ComplianceRadar uses a **deterministic, explainable scoring engine** (`backend/app/services/scoring_engine.py`). AI models never generate final scores.

Each account receives:
- **GTM Intent Score (0–100)**
- **Confidence Score**, **Signal Freshness Score** (time-decay over 90 days), **Data Quality Score**
- **Priority Tier**: `Hot` (>=75), `Warm` (>=45), `Cold` (<45), or `Insufficient Data`
- **Score Explanation**: Category contributions, data quality bonus, conflict penalties, and verification counts.

Weights and tier thresholds are configurable in **Settings (`/settings`)**.
