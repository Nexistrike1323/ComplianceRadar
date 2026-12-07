# HubSpot CRM Setup

1. In HubSpot, create a Private App with `crm.objects.companies.read` and `crm.objects.companies.write` scopes.
2. Copy the Private App token (`pat-...`).
3. In ComplianceRadar, open **HubSpot CRM (`/integrations/hubspot`)**, paste the token, and click **Save Configuration**.
4. Use **Test Connection** to verify credentials. Keep **Dry-Run Mode** enabled while validating payloads, then disable Dry-Run for live upserts.
