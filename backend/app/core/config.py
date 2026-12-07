from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


def _load_dotenv_if_present() -> None:
    env_candidates = [
        Path.cwd() / ".env",
        Path(__file__).resolve().parents[3] / ".env",
    ]
    for env_path in env_candidates:
        if env_path.is_file():
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
            break


_load_dotenv_if_present()


@dataclass
class Settings:
    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "ComplianceRadar"))
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "production"))
    app_version: str = field(default_factory=lambda: os.getenv("APP_VERSION", "1.0.0"))
    app_host: str = field(default_factory=lambda: os.getenv("APP_HOST", "0.0.0.0"))
    app_port: int = field(default_factory=lambda: int(os.getenv("APP_PORT", "8000")))
    frontend_url: str = field(default_factory=lambda: os.getenv("FRONTEND_URL", "http://localhost:3000"))
    cors_origins: List[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
            if o.strip()
        ]
    )

    app_secret_key: str = field(
        default_factory=lambda: os.getenv("APP_SECRET_KEY", "dev-insecure-secret-change-in-production-64chars")
    )
    encryption_key: str = field(default_factory=lambda: os.getenv("ENCRYPTION_KEY", ""))
    jwt_expire_minutes: int = field(
        default_factory=lambda: int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "480"))
    )
    csrf_enabled: bool = field(
        default_factory=lambda: os.getenv("CSRF_ENABLED", "true").lower() == "true"
    )

    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL",
            f"sqlite:///{Path(__file__).resolve().parents[2] / 'data' / 'complianceradar.db'}",
        )
    )
    valkey_url: str = field(default_factory=lambda: os.getenv("VALKEY_URL", "redis://localhost:6379/0"))

    ollama_base_url: str = field(default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))
    ollama_model: str = field(default_factory=lambda: os.getenv("OLLAMA_MODEL", "qwen2.5:3b"))
    ollama_timeout_seconds: int = field(
        default_factory=lambda: int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "60"))
    )

    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    anthropic_model: str = field(
        default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
    )

    hubspot_service_key: str = field(default_factory=lambda: os.getenv("HUBSPOT_SERVICE_KEY", ""))
    hubspot_base_url: str = field(
        default_factory=lambda: os.getenv("HUBSPOT_BASE_URL", "https://api.hubapi.com")
    )
    slack_webhook_url: str = field(default_factory=lambda: os.getenv("SLACK_WEBHOOK_URL", ""))

    http_timeout_seconds: int = field(
        default_factory=lambda: int(os.getenv("HTTP_REQUEST_TIMEOUT_SECONDS", "15"))
    )
    http_max_response_bytes: int = field(
        default_factory=lambda: int(os.getenv("HTTP_MAX_RESPONSE_BYTES", "2097152"))
    )
    http_per_host_delay_seconds: float = field(
        default_factory=lambda: float(os.getenv("HTTP_PER_HOST_DELAY_SECONDS", "1.5"))
    )
    respect_robots_txt: bool = field(
        default_factory=lambda: os.getenv("RESPECT_ROBOTS_TXT", "true").lower() == "true"
    )

    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    backup_dir: str = field(
        default_factory=lambda: os.getenv(
            "BACKUP_DIR", str(Path(__file__).resolve().parents[2] / "data" / "backups")
        )
    )


def get_settings() -> Settings:
    return Settings()
