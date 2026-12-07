"""
Restricted Local Management Service for ComplianceRadar.
Binds strictly to 127.0.0.1:8787 and exposes ONLY explicitly permitted
lifecycle operations (status, start, stop, restart, health, backup, logs, repair).
NEVER exposes arbitrary shell execution.
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import sys
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
WORKER_DIR = ROOT_DIR / "worker"
LOG_DIR = ROOT_DIR / "data" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def _resolve_backend_python() -> str:
    """Prefer the project's virtual environment Python when available."""
    win_venv = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
    unix_venv = BACKEND_DIR / ".venv" / "bin" / "python"
    if os.name == "nt" and win_venv.is_file():
        return str(win_venv)
    if unix_venv.is_file():
        return str(unix_venv)
    return sys.executable


class ProcessManager:
    def __init__(self) -> None:
        self.procs: Dict[str, Optional[subprocess.Popen]] = {
            "backend": None,
            "worker": None,
            "frontend": None,
        }

    def status(self) -> Dict[str, Any]:
        return {
            name: (p is not None and p.poll() is None)
            for name, p in self.procs.items()
        }

    def start_all(self) -> Dict[str, Any]:
        self.ensure_env()
        py_exe = _resolve_backend_python()
        if not (self.procs["backend"] and self.procs["backend"].poll() is None):
            bf = open(LOG_DIR / "backend.log", "a", encoding="utf-8")
            self.procs["backend"] = subprocess.Popen(
                [py_exe, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
                cwd=str(BACKEND_DIR),
                stdout=bf,
                stderr=subprocess.STDOUT,
            )
        if not (self.procs["worker"] and self.procs["worker"].poll() is None):
            wf = open(LOG_DIR / "worker.log", "a", encoding="utf-8")
            self.procs["worker"] = subprocess.Popen(
                [py_exe, str(WORKER_DIR / "worker.py")],
                cwd=str(ROOT_DIR),
                stdout=wf,
                stderr=subprocess.STDOUT,
            )
        if not (self.procs["frontend"] and self.procs["frontend"].poll() is None):
            npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
            if shutil.which(npm_cmd):
                ff = open(LOG_DIR / "frontend.log", "a", encoding="utf-8")
                self.procs["frontend"] = subprocess.Popen(
                    [npm_cmd, "run", "dev"],
                    cwd=str(FRONTEND_DIR),
                    stdout=ff,
                    stderr=subprocess.STDOUT,
                )
        return {"started": self.status(), "python": py_exe}

    def stop_all(self) -> Dict[str, Any]:
        for name, proc in self.procs.items():
            if proc and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
            self.procs[name] = None
        return {"stopped": True, "status": self.status()}

    def restart_all(self) -> Dict[str, Any]:
        self.stop_all()
        return self.start_all()

    def ensure_env(self) -> None:
        env_path = ROOT_DIR / ".env"
        example_path = ROOT_DIR / ".env.example"
        if not env_path.exists() and example_path.exists():
            content = example_path.read_text(encoding="utf-8")
            content = content.replace("replace-with-64-char-random-hex-secret", secrets.token_hex(32))
            try:
                from cryptography.fernet import Fernet
                content = content.replace("replace-with-url-safe-base64-fernet-key", Fernet.generate_key().decode())
            except Exception:
                pass
            content = content.replace(
                "postgresql+psycopg://complianceradar:change_me@localhost:5432/complianceradar",
                f"sqlite:///{(ROOT_DIR / 'data' / 'complianceradar.db').as_posix()}",
            )
            env_path.write_text(content, encoding="utf-8")

    def health(self) -> Dict[str, Any]:
        try:
            with urllib.request.urlopen("http://127.0.0.1:8000/api/diagnostics/health", timeout=3) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            return {"status": "offline", "error": str(exc), "services": self.status()}

    def backup_db(self) -> Dict[str, Any]:
        db_file = ROOT_DIR / "data" / "complianceradar.db"
        backup_dir = ROOT_DIR / "data" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        if not db_file.is_file():
            return {"ok": False, "error": "Local SQLite database not initialized yet."}
        import datetime
        ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
        dest = backup_dir / f"complianceradar_backup_{ts}.db"
        shutil.copy2(db_file, dest)
        return {"ok": True, "filename": dest.name, "size_bytes": dest.stat().st_size}

    def open_dashboard(self) -> Dict[str, Any]:
        webbrowser.open("http://localhost:3000")
        return {"opened": "http://localhost:3000"}

    def read_logs(self) -> Dict[str, str]:
        out: Dict[str, str] = {}
        for name in ("install.log", "backend.log", "worker.log", "frontend.log"):
            p = LOG_DIR / name
            out[name] = p.read_text(encoding="utf-8")[-4000:] if p.exists() else ""
        return out


MANAGER = ProcessManager()


class ManagementHandler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/status":
            self._send_json(200, {"services": MANAGER.status()})
        elif self.path == "/health":
            self._send_json(200, MANAGER.health())
        elif self.path == "/logs":
            self._send_json(200, MANAGER.read_logs())
        else:
            self._send_json(404, {"error": "Operation not permitted"})

    def do_POST(self) -> None:
        if self.path == "/start":
            self._send_json(200, MANAGER.start_all())
        elif self.path == "/stop":
            self._send_json(200, MANAGER.stop_all())
        elif self.path == "/restart":
            self._send_json(200, MANAGER.restart_all())
        elif self.path == "/backup":
            self._send_json(200, MANAGER.backup_db())
        elif self.path == "/open-dashboard":
            self._send_json(200, MANAGER.open_dashboard())
        else:
            self._send_json(404, {"error": "Operation not permitted"})

    def log_message(self, format: str, *args: Any) -> None:
        return


def run_management_server(port: int = 8787) -> None:
    server = HTTPServer(("127.0.0.1", port), ManagementHandler)
    server.serve_forever()


if __name__ == "__main__":
    run_management_server()
