# Automation Guide

The 12-stage GTM pipeline runs from **Automation Center (`/automation`)** or on a persistent background schedule (`worker/worker.py`):
1. Company Discovery -> 2. Data Normalization -> 3. Deduplication -> 4. Company Enrichment -> 5. Evidence Collection -> 6. Signal Detection -> 7. GTM Scoring -> 8. AI Research -> 9. Human Approval -> 10. HubSpot Synchronization -> 11. Slack Alerts -> 12. Execution Summary.

Active runs use a persistent `lock_key` to prevent overlapping executions. Failed stages can be retried individually without re-running the entire pipeline.
