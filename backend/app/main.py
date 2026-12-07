from __future__ import annotations

import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from app.api.routes import ai, auth, automation, companies, contacts, dashboard, diagnostics, integrations, leads, scoring, settings, signals
from app.core.config import get_settings
from app.core.logging_config import configure_logging, correlation_id_ctx, get_logger, record_api_debug
from app.db.sqlite_store import get_store

cfg = get_settings()
configure_logging(cfg.log_level)
logger = get_logger("main")

app = FastAPI(
    title="ComplianceRadar API",
    version=cfg.app_version,
    description="AI-Powered B2B GTM Intelligence, Account Discovery, Buying-Intent Detection & Sales Automation Platform",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cfg.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Correlation-ID"],
)


@app.middleware("http")
async def security_and_observability_middleware(request: Request, call_next):
    corr_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())[:12]
    token = correlation_id_ctx.set(corr_id)
    start = time.monotonic()
    try:
        response = await call_next(request)
    except Exception as exc:
        logger.exception("Unhandled server error", extra={"correlation_id": corr_id})
        get_store().add_system_log("CRITICAL", "api.middleware", f"Unhandled error: {exc}", correlation_id=corr_id)
        response = JSONResponse(status_code=500, content={"detail": "Internal server error", "correlation_id": corr_id})
    finally:
        correlation_id_ctx.reset(token)

    dur_ms = int((time.monotonic() - start) * 1000)
    response.headers["X-Correlation-ID"] = corr_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store"

    if request.url.path.startswith("/api/"):
        record_api_debug({
            "endpoint": request.url.path,
            "method": request.method,
            "status_code": response.status_code,
            "duration_ms": dur_ms,
            "correlation_id": corr_id,
        })
    return response


@app.on_event("startup")
def on_startup() -> None:
    get_store()
    logger.info("ComplianceRadar backend initialized")



@app.get("/metrics", response_class=PlainTextResponse)
def prometheus_metrics():
    store = get_store()
    companies = store.query_one("SELECT COUNT(*) AS c FROM companies")["c"]
    signals = store.query_one("SELECT COUNT(*) AS c FROM signal_observations WHERE verification_status = 'TRUE'")["c"]
    runs = store.query_one("SELECT COUNT(*) AS c FROM pipeline_runs")["c"]
    return (
        "# HELP complianceradar_companies_total Total target accounts\n"
        "# TYPE complianceradar_companies_total gauge\n"
        f"complianceradar_companies_total {companies}\n"
        "# HELP complianceradar_verified_signals_total Total verified buying signals\n"
        "# TYPE complianceradar_verified_signals_total gauge\n"
        f"complianceradar_verified_signals_total {signals}\n"
        "# HELP complianceradar_pipeline_runs_total Total pipeline runs\n"
        "# TYPE complianceradar_pipeline_runs_total counter\n"
        f"complianceradar_pipeline_runs_total {runs}\n"
    )

@app.get("/healthz")
def healthz():
    return {"status": "ok", "version": cfg.app_version}


app.include_router(auth.router)
app.include_router(auth.users_router)
app.include_router(dashboard.router)
app.include_router(companies.router)
app.include_router(contacts.router)
app.include_router(signals.router)
app.include_router(scoring.router)
app.include_router(ai.router)
app.include_router(leads.router)
app.include_router(integrations.router)
app.include_router(automation.router)
app.include_router(diagnostics.router)
app.include_router(settings.router)
