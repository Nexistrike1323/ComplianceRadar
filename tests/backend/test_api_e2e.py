import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.db.sqlite_store import SQLiteStore, set_store
from app.main import app


class TestEndToEndAPI(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteStore(":memory:")
        set_store(self.store)
        self.client = TestClient(app)

    def test_full_platform_workflow(self):
        # 1. Setup status & Admin creation
        met = self.client.get("/metrics")
        self.assertEqual(met.status_code, 200)
        self.assertIn("complianceradar_companies_total", met.text)
        st = self.client.get("/api/auth/setup-status")
        self.assertEqual(st.status_code, 200)
        self.assertFalse(st.json()["has_admin"])

        setup = self.client.post("/api/auth/setup-admin", json={
            "email": "admin@complianceradar.local",
            "full_name": "Primary Admin",
            "password": "AdminPassword123!",
        })
        self.assertEqual(setup.status_code, 200)
        token = setup.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Company creation & CSV import
        c_res = self.client.post("/api/companies", headers=headers, json={
            "name": "CyberShield Corp",
            "domain": "cybershield.example",
            "industry": "Cybersecurity",
            "geography": "United States",
        })
        self.assertEqual(c_res.status_code, 200)
        cid = c_res.json()["company"]["id"]

        # 3. Add public evidence & detect signals
        ev_res = self.client.post("/api/evidence", headers=headers, json={
            "company_id": cid,
            "source_url": "https://cybershield.example/careers",
            "title": "Security Hiring & Compliance",
            "text": "Hiring Cloud Security Engineer for SOC 2 Type II implementation and public RFP for security platform procurement.",
        })
        self.assertEqual(ev_res.status_code, 200)
        self.assertGreaterEqual(len(ev_res.json()["signals"]), 2)

        # 4. Account 360 & Dashboard KPIs
        a360 = self.client.get(f"/api/companies/{cid}/360", headers=headers)
        brief_md = self.client.get(f"/api/companies/{cid}/brief-export", headers=headers)
        self.assertEqual(brief_md.status_code, 200)
        self.assertIn("Account Intelligence Brief", brief_md.json()["markdown"])
        self.assertEqual(a360.status_code, 200)
        self.assertGreater(a360.json()["score"]["gtm_intent_score"], 40)

        dash = self.client.get("/api/dashboard/overview", headers=headers)
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.json()["kpis"]["total_target_accounts"], 1)

        # 5. AI Research & Sales Assistant
        ai_res = self.client.post(f"/api/ai/research/{cid}", headers=headers)
        self.assertEqual(ai_res.status_code, 200)
        sa_res = self.client.post(f"/api/ai/sales-assistant/{cid}", headers=headers)
        self.assertEqual(sa_res.status_code, 200)

        # 6. Routing Rule, Inbound Lead, Approval & Dry-Run HubSpot Sync
        self.client.post("/api/routing-rules", headers=headers, json={
            "name": "Priority Rule",
            "min_gtm_score": 40.0,
            "assign_owner_email": "ae@complianceradar.local",
        })
        lead_res = self.client.post("/api/leads/webhook", json={
            "email": "ciso@cybershield.example",
            "full_name": "Alex Morgan",
            "company_name": "CyberShield Corp",
        })
        self.assertEqual(lead_res.status_code, 200)
        self.assertEqual(lead_res.json()["qualification_status"], "qualified")

        approvals = self.client.get("/api/approvals", headers=headers).json()["items"]
        self.assertEqual(len(approvals), 1)
        dec = self.client.post(f"/api/approvals/{approvals[0]['id']}/decide", headers=headers, json={"decision": "approved"})
        self.assertEqual(dec.status_code, 200)
        self.assertEqual(dec.json()["crm_sync"]["status"], "dry_run_ok")

        # 7. Run 12-stage Automation Pipeline
        pipe = self.client.post("/api/automation/run", headers=headers, json={"skip_web_fetch": True})
        self.assertEqual(pipe.status_code, 200)
        self.assertEqual(pipe.json()["run"]["status"], "completed")
        self.assertEqual(len(pipe.json()["stages"]), 12)

        # 8. Diagnostics Report & Backup/Demo Seed/Reset
        rep = self.client.get("/api/diagnostics/report", headers=headers)
        self.assertEqual(rep.status_code, 200)
        self.assertIn("system_health", rep.json())

        bkp = self.client.post("/api/settings/backup", headers=headers)
        self.assertEqual(bkp.status_code, 200)

        seed = self.client.post("/api/settings/demo/seed", headers=headers)
        self.assertEqual(seed.status_code, 200)
        reset = self.client.post("/api/settings/demo/reset", headers=headers)
        self.assertEqual(reset.status_code, 200)


if __name__ == "__main__":
    unittest.main()
