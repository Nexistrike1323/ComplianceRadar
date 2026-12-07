# ComplianceRadar

**AI-Powered B2B GTM Intelligence, Account Discovery, Buying-Intent Detection, Lead Prioritization & Sales Automation Platform**

ComplianceRadar answers the core GTM question:
> *Which companies should our sales team target today, why should they target them, what evidence supports that decision, and what should they do next?*

Security intelligence is an input to GTM decision-making—not the product itself. ComplianceRadar turns public buying signals, deterministic scoring, and evidence-grounded local AI research into prioritized pipeline and sales-ready actions.

## Quick Start (Non-Technical Windows Users)
1. Extract `ComplianceRadar_COMPLETE.zip`.
2. Double-click `desktop/ComplianceRadar_Launcher.bat` (or run `python desktop/launcher.py`).
3. Click **Check Requirements**, then **Install / Repair**, then **Start Application**, then **Open Dashboard**.
4. Complete the 9-step **First-Run Setup Wizard** in your browser (`http://localhost:3000`).

## Container Deployment (Docker / Podman)
```bash
cp .env.example .env
docker compose -f infrastructure/docker-compose.yml up -d
# Or with free Podman:
podman compose -f infrastructure/podman-compose.yml up -d
```

## Documentation Index
- [Installation Guide](docs/INSTALLATION.md)
- [User Guide](docs/USER_GUIDE.md)
- [Configuration](docs/CONFIGURATION.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Database Schema (27 Tables)](docs/DATABASE_SCHEMA.md)
- [API Reference](docs/API_REFERENCE.md)
- [GTM Scoring](docs/GTM_SCORING.md)
- [Signal Detection](docs/SIGNAL_DETECTION.md)
- [AI Pipeline & Ollama Setup](docs/AI_PIPELINE.md)
- [HubSpot Setup](docs/HUBSPOT_SETUP.md)
- [Slack Setup](docs/SLACK_SETUP.md)
- [Automation Guide](docs/AUTOMATION_GUIDE.md)
- [Debugger & Diagnostics Guide](docs/DEBUGGER_GUIDE.md)
- [Security](docs/SECURITY.md)
- [Backup & Restore](docs/BACKUP_RESTORE.md)
- [Testing](docs/TESTING.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
