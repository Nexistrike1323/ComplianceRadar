import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.db.sqlite_store import SQLiteStore
from app.services.discovery import add_evidence_document, create_or_get_company
from app.services.scoring_engine import score_company
from app.services.signal_engine import detect_and_store_signals_for_evidence


class TestScoringEngine(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteStore(":memory:")

    def test_insufficient_data_tier(self):
        comp, _ = create_or_get_company(self.store, name="Minimal Co", domain="minimal.io")
        sc = score_company(self.store, comp["id"])
        self.assertEqual(sc["priority_tier"], "Insufficient Data")
        self.assertEqual(sc["gtm_intent_score"], 0.0)

    def test_hot_tier_and_explanation(self):
        comp, _ = create_or_get_company(
            self.store,
            name="HotSec Inc",
            domain="hotsec.io",
            industry="FinTech",
            geography="United States",
        )
        self.store.execute("UPDATE companies SET enrichment_status = 'enriched' WHERE id = ?", (comp["id"],))
        doc = add_evidence_document(
            self.store,
            company_id=comp["id"],
            source_url="https://hotsec.io/rfp",
            title="RFP & Hiring",
            text=(
                "HotSec raised $50M in Series B funding. We are hiring an Application Security Engineer "
                "for our SOC 2 Type II implementation and issued a public RFP for security platform procurement."
            ),
            source_credibility=0.95,
        )
        detect_and_store_signals_for_evidence(self.store, company_id=comp["id"], evidence_id=doc["id"])
        sc = score_company(self.store, comp["id"])
        self.assertGreaterEqual(sc["gtm_intent_score"], 75.0)
        self.assertEqual(sc["priority_tier"], "Hot")
        exp = json.loads(sc["explanation_json"])
        self.assertIn("security_hiring", exp["category_contributions"])
        self.assertIn("vendor_evaluation", exp["category_contributions"])

        hist = self.store.query_all("SELECT * FROM score_history WHERE company_id = ?", (comp["id"],))
        self.assertEqual(len(hist), 1)


if __name__ == "__main__":
    unittest.main()
