# Installation Guide

## Prerequisites
- **Python 3.11+** (includes `tkinter` for the graphical launcher)
- **Node.js 18+** & `npm` (for the Next.js frontend)
- **Optional**: PostgreSQL 16+ & Valkey 8+ (or Docker / Podman). Without PostgreSQL, ComplianceRadar runs out-of-the-box in portable SQLite mode (`data/complianceradar.db`).
- **Optional**: Ollama (`http://localhost:11434`) with `qwen2.5:3b` for local AI inference.

## Windows Graphical Installation (No Manual PowerShell Required)
1. Download and extract `ComplianceRadar_COMPLETE.zip`.
2. Double-click `desktop/ComplianceRadar_Launcher.bat`.
3. In the **ComplianceRadar Control Center** window:
   - Click **Check Requirements** to verify Python and Node.js.
   - Click **Install / Repair** to create the virtual environment and install dependencies.
   - Click **Start Application** to start the Backend (`:8000`), Worker, and Frontend (`:3000`).
   - Click **Open Dashboard** to launch the First-Run Setup Wizard in your browser.

## Container Installation (Podman / Docker)
Podman is a free, open-source alternative to Docker Desktop:
```bash
cp .env.example .env
podman compose -f infrastructure/podman-compose.yml up -d
```
