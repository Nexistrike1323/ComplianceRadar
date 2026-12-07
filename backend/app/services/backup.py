from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from app.core.config import get_settings
from app.db.sqlite_store import SQLiteStore


def create_backup(store: SQLiteStore) -> Dict[str, Any]:
    settings = get_settings()
    backup_dir = Path(settings.backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"complianceradar_backup_{ts}.db"
    dest = backup_dir / filename

    if store.db_path == ":memory:":
        # Export JSON snapshot for in-memory test DBs
        filename = f"complianceradar_backup_{ts}.json"
        dest = backup_dir / filename
        data = export_all_data(store)
        dest.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    else:
        shutil.copy2(store.db_path, dest)

    return {
        "filename": filename,
        "size_bytes": dest.stat().st_size,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def list_backups() -> List[Dict[str, Any]]:
    backup_dir = Path(get_settings().backup_dir)
    if not backup_dir.exists():
        return []
    items = []
    for p in sorted(backup_dir.iterdir(), reverse=True):
        if p.is_file() and (p.suffix in (".db", ".json")):
            items.append({
                "filename": p.name,
                "size_bytes": p.stat().st_size,
                "created_at": datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat(),
            })
    return items


def restore_backup(store: SQLiteStore, filename: str) -> Dict[str, Any]:
    # Prevent path traversal
    safe_name = Path(filename).name
    if safe_name != filename or ".." in filename:
        raise ValueError("Invalid backup filename.")
    src = Path(get_settings().backup_dir) / safe_name
    if not src.is_file():
        raise FileNotFoundError(f"Backup '{safe_name}' not found.")

    if store.db_path != ":memory:" and src.suffix == ".db":
        shutil.copy2(src, store.db_path)
    return {"status": "restored", "filename": safe_name}


def export_all_data(store: SQLiteStore) -> Dict[str, Any]:
    tables = [
        "companies",
        "contacts",
        "evidence_documents",
        "signal_observations",
        "account_scores",
        "score_history",
        "lead_records",
        "routing_rules",
        "ai_research_briefs",
        "crm_sync_records",
        "alert_records",
        "pipeline_runs",
    ]
    payload: Dict[str, Any] = {"exported_at": datetime.now(timezone.utc).isoformat(), "tables": {}}
    for t in tables:
        payload["tables"][t] = store.query_all(f"SELECT * FROM {t}")
    return payload
