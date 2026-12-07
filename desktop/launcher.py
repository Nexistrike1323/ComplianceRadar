"""
ComplianceRadar Graphical Installer & Application Lifecycle Launcher.
Allows non-technical users to check requirements, install, start, stop,
restart, check health, backup database, inspect logs, and open ComplianceRadar
without manually typing PowerShell commands.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import scrolledtext

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from desktop.management_service import MANAGER, run_management_server  # noqa: E402
from installer.check_requirements import check_all  # noqa: E402


class LauncherApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("ComplianceRadar — Installer & Lifecycle Manager")
        self.root.geometry("780x580")

        header = tk.Label(root, text="ComplianceRadar Control Center", font=("Segoe UI", 16, "bold"))
        header.pack(pady=(12, 2))
        sub = tk.Label(root, text="AI-Powered B2B GTM Intelligence & Sales Automation", font=("Segoe UI", 10))
        sub.pack(pady=(0, 10))

        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=6)

        buttons = [
            ("Check Requirements", self.on_check),
            ("Install / Repair", self.on_install),
            ("Start Application", self.on_start),
            ("Stop Application", self.on_stop),
            ("Restart", self.on_restart),
            ("System Health", self.on_health),
            ("Backup Database", self.on_backup),
            ("Open Dashboard", self.on_open),
            ("View Logs", self.on_logs),
        ]
        for idx, (label, cmd) in enumerate(buttons):
            b = tk.Button(btn_frame, text=label, width=16, command=cmd)
            b.grid(row=idx // 3, column=idx % 3, padx=5, pady=4)

        self.status_var = tk.StringVar(value="Status: Ready")
        tk.Label(root, textvariable=self.status_var, font=("Segoe UI", 10, "bold")).pack(pady=4)

        self.log_box = scrolledtext.ScrolledText(root, width=92, height=22, font=("Consolas", 9))
        self.log_box.pack(padx=12, pady=8, fill=tk.BOTH, expand=True)

        t = threading.Thread(target=run_management_server, daemon=True)
        t.start()
        self.append_log("Restricted local management service listening on 127.0.0.1:8787")

    def append_log(self, text: str) -> None:
        self.log_box.insert(tk.END, text + "\n")
        self.log_box.see(tk.END)

    def on_check(self) -> None:
        res = check_all()
        self.append_log("=== System Requirements Check ===")
        for k, v in res.items():
            self.append_log(f"  {k}: {v}")

    def on_install(self) -> None:
        def _run():
            self.status_var.set("Status: Installing / Repairing...")
            if os.name == "nt":
                script = ROOT_DIR / "installer" / "install_windows.ps1"
                cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(script)]
            else:
                script = ROOT_DIR / "installer" / "install_linux_mac.sh"
                cmd = ["bash", str(script)]
            proc = subprocess.Popen(cmd, cwd=str(ROOT_DIR), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            assert proc.stdout is not None
            for line in proc.stdout:
                self.root.after(0, self.append_log, line.rstrip())
            rc = proc.wait()
            self.root.after(0, self.status_var.set, f"Status: Install finished (code {rc})")

        threading.Thread(target=_run, daemon=True).start()

    def on_start(self) -> None:
        res = MANAGER.start_all()
        self.status_var.set("Status: Application Running")
        self.append_log(f"Started services: {res}")

    def on_stop(self) -> None:
        res = MANAGER.stop_all()
        self.status_var.set("Status: Application Stopped")
        self.append_log(f"Stopped services: {res}")

    def on_restart(self) -> None:
        res = MANAGER.restart_all()
        self.status_var.set("Status: Application Restarted")
        self.append_log(f"Restarted services: {res}")

    def on_health(self) -> None:
        res = MANAGER.health()
        self.append_log(f"=== System Health ===\n{res}")

    def on_backup(self) -> None:
        res = MANAGER.backup_db()
        self.append_log(f"Backup result: {res}")

    def on_open(self) -> None:
        MANAGER.open_dashboard()
        self.append_log("Opened http://localhost:3000 in default browser.")

    def on_logs(self) -> None:
        logs = MANAGER.read_logs()
        for name, content in logs.items():
            if content:
                self.append_log(f"--- {name} ---\n{content[-1000:]}")


if __name__ == "__main__":
    tk_root = tk.Tk()
    app = LauncherApp(tk_root)
    tk_root.protocol("WM_DELETE_WINDOW", lambda: (MANAGER.stop_all(), tk_root.destroy()))
    tk_root.mainloop()
