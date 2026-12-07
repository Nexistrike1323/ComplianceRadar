# Troubleshooting

- **Ollama shows offline in System Health**: Ensure Ollama is running on `http://localhost:11434` and `qwen2.5:3b` is pulled (`ollama pull qwen2.5:3b`). ComplianceRadar continues operating with its evidence-grounded deterministic synthesizer if Ollama is offline.
- **HubSpot sync fails with 401**: Re-enter a valid Private App token in **HubSpot CRM (`/integrations/hubspot`)** and run **Test Connection**.
- **Port 3000 or 8000 already in use**: Stop existing processes via the **ComplianceRadar Control Center** (`desktop/launcher.py`) and click **Restart**.
