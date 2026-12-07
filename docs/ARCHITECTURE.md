# Architecture Overview

ComplianceRadar is structured as a modular monorepo:
- **Frontend (`frontend/`)**: Next.js 14 App Router, TypeScript, Tailwind CSS, Recharts, Lucide Icons.
- **Backend (`backend/`)**: FastAPI REST API, Pydantic validation, PBKDF2-SHA256 auth, HMAC-SHA256 JWTs, Fernet credential encryption, SSRF-protected web fetcher, 6-category Signal Engine, deterministic Scoring Engine, AI Research Engine, HubSpot/Slack clients, and Diagnostics Engine.
- **Database (`backend/app/db/`, `backend/migrations/`)**: 27 normalized tables with UUID PKs, foreign keys, and Alembic migrations for PostgreSQL 16+ (plus portable SQLite mode).
- **Worker (`worker/worker.py`)**: Persistent background scheduler executing due pipeline jobs.
- **Desktop Launcher (`desktop/`)**: Tkinter GUI + restricted local management service (`127.0.0.1:8787`, no shell execution).
