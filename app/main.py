"""Small service for practicing Docker, Kubernetes, and CloudWatch operations."""

from __future__ import annotations

import json
import logging
import os
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(message)s")
logger = logging.getLogger("ops-demo")

APP_NAME = os.getenv("APP_NAME", "ops-observability-demo")
APP_VERSION = os.getenv("APP_VERSION", "0.1.0")

app = FastAPI(title="Ops Observability Demo", version=APP_VERSION)

# Prometheus metrics. The "route" label uses the route template (e.g. "/info"),
# never the raw URL, so unknown paths cannot explode label cardinality.
REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests handled, by method, route, and status code.",
    ["method", "route", "status_code"],
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds, by method and route.",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)
IN_PROGRESS = Gauge("http_requests_in_progress", "HTTP requests currently being handled.")
BUILD_INFO = Gauge("app_build_info", "Static build information.", ["service", "version"])
BUILD_INFO.labels(service=APP_NAME, version=APP_VERSION).set(1)


def _route_label(request: Request) -> str:
    route = request.scope.get("route")
    return getattr(route, "path", "unmatched")


@app.middleware("http")
async def observe_request(request: Request, call_next):
    started = time.perf_counter()
    IN_PROGRESS.inc()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        IN_PROGRESS.dec()
        elapsed = time.perf_counter() - started
        route = _route_label(request)
        REQUESTS.labels(request.method, route, str(status_code)).inc()
        LATENCY.labels(request.method, route).observe(elapsed)
        logger.info(
            json.dumps(
                {
                    "service": APP_NAME,
                    "method": request.method,
                    "path": request.url.path,
                    "route": route,
                    "status_code": status_code,
                    "duration_ms": round(elapsed * 1000, 2),
                }
            )
        )


@app.get("/")
def home():
    return {
        "service": APP_NAME,
        "version": APP_VERSION,
        "message": "Hello from the cloud operations learning lab.",
        "next": "Try /healthz, /readyz, /info, and /metrics",
    }


@app.get("/healthz")
def health():
    """Liveness endpoint: the process is responding."""
    return {"status": "healthy"}


@app.get("/readyz")
def readiness():
    """Readiness endpoint: toggle APP_READY=false to practice an unready pod."""
    ready = os.getenv("APP_READY", "true").lower() == "true"
    if not ready:
        return JSONResponse(status_code=503, content={"status": "not ready"})
    return {"status": "ready"}


@app.get("/info")
def info():
    return {
        "service": APP_NAME,
        "version": APP_VERSION,
        "environment": os.getenv("APP_ENV", "local"),
        "hostname": os.getenv("HOSTNAME", "local-process"),
    }


@app.get("/metrics", include_in_schema=False)
def metrics():
    """Prometheus scrape endpoint."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/error")
def deliberate_error():
    """A safe demo endpoint for learning how HTTP errors appear in logs and metrics."""
    logger.error(json.dumps({"service": APP_NAME, "event": "demo_error", "status_code": 500}))
    return JSONResponse(status_code=500, content={"detail": "Intentional demo error for log practice"})
