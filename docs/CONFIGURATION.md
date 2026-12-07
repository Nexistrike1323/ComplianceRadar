# Configuration Guide

## Dashboard-First Configuration
Daily settings are managed in **Settings (`/settings`)**, **HubSpot CRM (`/integrations/hubspot`)**, and **Slack Alerting (`/integrations/slack`)**:
- **Required**: Administrator account, Company Profile.
- **Default Local AI**: `OLLAMA_BASE_URL=http://localhost:11434`, `OLLAMA_MODEL=qwen2.5:3b`.
- **Optional Integrations**: HubSpot (`HUBSPOT_SERVICE_KEY`), Slack (`SLACK_WEBHOOK_URL`), Anthropic Claude (`ANTHROPIC_API_KEY`).

All secrets entered in the UI are encrypted at rest with Fernet (`ENCRYPTION_KEY`), masked on display, never returned in plaintext after saving, and redacted from logs.
