$ErrorActionPreference = "Stop"
Write-Host "[ComplianceRadar] Starting Windows setup..."
python installer/check_requirements.py

if (-Not (Test-Path "backend\.venv")) {
    Write-Host "[ComplianceRadar] Creating Python virtual environment..."
    python -m venv backend\.venv
}

Write-Host "[ComplianceRadar] Installing Python backend dependencies..."
& backend\.venv\Scripts\pip.exe install --upgrade pip
& backend\.venv\Scripts\pip.exe install -r backend\requirements.txt

if (Get-Command npm -ErrorAction SilentlyContinue) {
    Write-Host "[ComplianceRadar] Installing Frontend dependencies..."
    Push-Location frontend
    npm install
    Pop-Location
} else {
    Write-Warning "Node.js/npm not found. Install Node.js 18+ to run the Next.js frontend."
}

Write-Host "[ComplianceRadar] Setup complete!"
