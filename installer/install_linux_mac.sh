#!/usr/bin/env bash
set -euo pipefail

echo "[ComplianceRadar] Checking system requirements..."
python3 installer/check_requirements.py

if [ ! -d "backend/.venv" ]; then
  echo "[ComplianceRadar] Creating Python virtual environment..."
  python3 -m venv backend/.venv
fi

echo "[ComplianceRadar] Installing Python backend dependencies..."
backend/.venv/bin/pip install --upgrade pip
backend/.venv/bin/pip install -r backend/requirements.txt

if command -v npm >/dev/null 2>&1; then
  echo "[ComplianceRadar] Installing Frontend dependencies..."
  (cd frontend && npm install)
else
  echo "WARNING: Node.js/npm not found. Install Node.js 18+ to run the Next.js frontend."
fi

echo "[ComplianceRadar] Setup complete!"
