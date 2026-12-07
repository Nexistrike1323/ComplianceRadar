from __future__ import annotations

import contextvars
import json
import logging
import traceback
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional

from app.core.security import redact_secrets

correlation_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="-")

_LOG_BUFFER: Deque[Dict[str, Any]] = deque(maxlen=1000)
_API_DEBUG_BUFFER: Deque[Dict[str, Any]] = deque(maxlen=500)
_AI_DEBUG_BUFFER: Deque[Dict[str, Any]] = deque(maxlen=300)


class RedactingJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "module": record.name,
            "correlation_id": getattr(record, "correlation_id", correlation_id_ctx.get()),
            "error_code": getattr(record, "error_code", None),
            "pipeline_run_id": getattr(record, "pipeline_run_id", None),
            "stage": getattr(record, "stage", None),
            "message": redact_secrets(record.getMessage()),
        }
        if record.exc_info:
            entry["stack_trace"] = redact_secrets("".join(traceback.format_exception(*record.exc_info)))
        _LOG_BUFFER.appendleft(entry)
        return json.dumps(entry)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger("complianceradar")
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(RedactingJsonFormatter())
        root.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"complianceradar.{name}")


def record_api_debug(entry: Dict[str, Any]) -> None:
    sanitized = dict(entry)
    if "request_preview" in sanitized and isinstance(sanitized["request_preview"], str):
        sanitized["request_preview"] = redact_secrets(sanitized["request_preview"])
    if "response_preview" in sanitized and isinstance(sanitized["response_preview"], str):
        sanitized["response_preview"] = redact_secrets(sanitized["response_preview"])
    sanitized.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    _API_DEBUG_BUFFER.appendleft(sanitized)


def record_ai_debug(entry: Dict[str, Any]) -> None:
    sanitized = dict(entry)
    sanitized.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    _AI_DEBUG_BUFFER.appendleft(sanitized)


def get_recent_logs(
    *,
    level: Optional[str] = None,
    module: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    items = list(_LOG_BUFFER)
    if level:
        items = [i for i in items if i.get("level") == level.upper()]
    if module:
        items = [i for i in items if module.lower() in (i.get("module") or "").lower()]
    if search:
        q = search.lower()
        items = [i for i in items if q in json.dumps(i).lower()]
    return items[:limit]


def get_api_debug_events(limit: int = 100) -> List[Dict[str, Any]]:
    return list(_API_DEBUG_BUFFER)[:limit]


def get_ai_debug_events(limit: int = 100) -> List[Dict[str, Any]]:
    return list(_AI_DEBUG_BUFFER)[:limit]
