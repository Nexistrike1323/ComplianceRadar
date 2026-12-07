# Backup & Restore Guide

1. Open **Settings (`/settings`) -> Database Backups & Demo Mode**.
2. Click **Create Backup** to generate a timestamped database snapshot in `BACKUP_DIR` (`./data/backups`).
3. Use `POST /api/settings/restore` (or the Settings UI) to restore a verified backup file (path traversal is blocked).
4. Use `GET /api/settings/export` to export all GTM tables as JSON.
