import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.db.sqlite_store import SQLiteStore
import httpx
from app.services.discovery import add_evidence_document, create_or_get_company, enrich_company_from_public_web, import_companies_csv, normalize_domain
from app.services.signal_engine import classify_evidence_text, detect_and_store_signals_for_evidence


class TestDiscoveryAndSignals(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteStore(":memory:")

    def test_domain_normalization_and_dedupe(self):
        self.assertEqual(normalize_domain("HTTPS://www.Example.COM/about"), "example.com")
        c1, created1 = create_or_get_company(self.store, name="Example Inc", domain="https://www.example.com")
        c2, created2 = create_or_get_company(self.store, name="Example Duplicate", domain="example.com")
        self.assertTrue(created1)
        self.assertFalse(created2)
        self.assertEqual(c1["id"], c2["id"])

    def test_csv_import(self):
        csv_data = "name,domain,industry,geography\nAlpha Sec,alphasec.io,Cybersecurity,US\nAlpha Dup,https://www.alphasec.io,Cybersecurity,US"
        res = import_companies_csv(self.store, csv_data)
        self.assertEqual(res["created"], 1)
        self.assertEqual(res["duplicates"], 1)

    def test_six_signal_categories_and_false_unknown(self):
        # Security hiring TRUE
        r1 = classify_evidence_text("We are hiring an Application Security Engineer to join our product security team.")
        self.assertEqual(r1[0]["category"], "security_hiring")
        self.assertEqual(r1[0]["verification_status"], "TRUE")

        # Generic careers page FALSE
        r_generic = classify_evidence_text("Join our team! View all open positions across security and marketing.")
        self.assertEqual(r_generic[0]["verification_status"], "FALSE")

        # Vendor evaluation TRUE
        r2 = classify_evidence_text("Published public RFP #2026-09 for security platform procurement and vendor selection.")
        self.assertEqual(r2[0]["category"], "vendor_evaluation")
        self.assertEqual(r2[0]["verification_status"], "TRUE")

        # Funding & growth TRUE
        r3 = classify_evidence_text("Company raised $30M in Series B funding to scale enterprise operations.")
        self.assertEqual(r3[0]["category"], "funding_growth")

        # Compliance initiative TRUE
        r4 = classify_evidence_text("Initiated SOC 2 Type II implementation and security governance modernization.")
        self.assertEqual(r4[0]["category"], "compliance_initiative")

        # Market expansion TRUE
        r5 = classify_evidence_text("Announced expanding into Europe and opening new headquarters in Frankfurt.")
        self.assertEqual(r5[0]["category"], "market_expansion")

        # Security incident TRUE (with risk context rationale)
        r6 = classify_evidence_text("Filed 8-K cybersecurity incident disclosure regarding unauthorized access.")
        self.assertEqual(r6[0]["category"], "security_incident")
        self.assertIn("risk context", r6[0]["rationale"])

        # Insufficient evidence -> UNKNOWN
        r_unk = classify_evidence_text("Short text.")
        self.assertEqual(r_unk[0]["verification_status"], "UNKNOWN")

    def test_signal_deduplication(self):
        comp, _ = create_or_get_company(self.store, name="Beta Corp", domain="betacorp.io")
        doc = add_evidence_document(
            self.store,
            company_id=comp["id"],
            source_url="https://betacorp.io/careers",
            title="Careers",
            text="We are looking for a Cloud Security Engineer for our SOC 2 Type II implementation.",
        )
        s1 = detect_and_store_signals_for_evidence(self.store, company_id=comp["id"], evidence_id=doc["id"])
        s2 = detect_and_store_signals_for_evidence(self.store, company_id=comp["id"], evidence_id=doc["id"])
        self.assertEqual(len(s1), 2)
        self.assertEqual({x["id"] for x in s1}, {x["id"] for x in s2})



    def test_deep_crawl_subpages_robots_greenhouse_sec_and_contacts(self):
        comp, _ = create_or_get_company(self.store, name="AcmeSec", domain="acmesec.example")

        def handler(request: httpx.Request) -> httpx.Response:
            u = str(request.url)
            if u == "https://acmesec.example/robots.txt":
                return httpx.Response(200, text="User-agent: *\nDisallow: /news\n")
            if u == "https://acmesec.example":
                return httpx.Response(200, text="<html><title>AcmeSec</title><meta name='description' content='Cloud security'><body>Welcome to AcmeSec. <a href='https://boards.greenhouse.io/acmesec'>Jobs</a></body></html>")
            if u == "https://acmesec.example/security":
                return httpx.Response(200, text="<html><body>We completed our SOC 2 Type II implementation and use app.vanta.com trust center.</body></html>")
            if u == "https://acmesec.example/about":
                return httpx.Response(200, text="<html><body>Leadership: Elena Vance - Chief Information Security Officer leads our security team.</body></html>")
            if u == "https://acmesec.example/news":
                raise AssertionError("robots.txt Disallow: /news was not respected!")
            if u == "https://boards-api.greenhouse.io/v1/boards/acmesec/jobs":
                return httpx.Response(200, json={"jobs": [{"title": "Application Security Engineer", "absolute_url": "https://boards.greenhouse.io/acmesec/jobs/1"}]})
            if u == "https://www.sec.gov/files/company_tickers.json":
                return httpx.Response(200, json={"0": {"cik_str": 12345, "ticker": "ACME", "title": "AcmeSec Corp"}})
            if u == "https://data.sec.gov/submissions/CIK0000012345.json":
                return httpx.Response(200, json={"filings": {"recent": {"form": ["8-K"], "filingDate": ["2026-11-01"], "items": ["1.05"]}}})
            return httpx.Response(404, text="Not Found")

        client = httpx.Client(transport=httpx.MockTransport(handler))
        res = enrich_company_from_public_web(
            self.store,
            comp["id"],
            client=client,
            resolve_dns=False,
            deep_crawl=True,
            include_sec_edgar=True,
        )
        self.assertEqual(res["status"], "enriched")
        self.assertGreaterEqual(res["pages_crawled"], 3)
        self.assertGreaterEqual(res["evidence_count"], 5)
        self.assertGreaterEqual(res["contacts_extracted"], 1)
        self.assertIn("Vanta Trust Center", res["tech_hints"])
        self.assertIn("SOC 2 Mentioned", res["tech_hints"])


if __name__ == "__main__":
    unittest.main()
