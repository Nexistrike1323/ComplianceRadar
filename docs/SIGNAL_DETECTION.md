# Signal Detection Engine

Six GTM buying signal categories (`backend/app/services/signal_engine.py`):
1. `security_hiring`: Specific security engineering/leadership roles (generic careers pages are classified `FALSE`).
2. `vendor_evaluation`: Public RFPs, procurement notices, vendor selection processes.
3. `funding_growth`: Verified funding rounds, investments, acquisitions.
4. `compliance_initiative`: Active SOC 2 Type II, ISO 27001, FedRAMP, or governance modernization initiatives.
5. `market_expansion`: New geographic regions, headquarters, or enterprise product launches.
6. `security_incident`: Public security incident disclosures (explicitly treated as risk context, not guaranteed purchase intent).

Every signal supports `TRUE`, `FALSE`, and `UNKNOWN` verification states and uses SHA-256 `dedupe_key` hashing to prevent duplicate evidence inflation.
