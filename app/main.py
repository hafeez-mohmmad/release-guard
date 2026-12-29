"""Release Guard demo app."""
import os
import random
import time

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

# Settings come from environment variables
APP_ENV = os.getenv("APP_ENV", "development")
APP_VERSION = os.getenv("APP_VERSION", "dev")
FAIL_RATE = float(os.getenv("FAIL_RATE", "0"))  # 0.0 = never fail, 1.0 = always fail

REQUESTS = Counter("http_requests_total", "Total HTTP requests", ["path", "status"])
DURATION = Histogram("http_request_duration_seconds", "Request duration", ["path"])

app = FastAPI(title="Release Guard")


@app.middleware("http")
async def record_metrics(request: Request, call_next):
    """Count and time every request, including ones that crash."""
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        # Use the route name, so random URLs don't create endless labels
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        if path != "/metrics":
            REQUESTS.labels(path=path, status=str(status)).inc()
            DURATION.labels(path=path).observe(time.perf_counter() - start)


@app.get("/")
def home():
    # Demo switch for the canary rollback: fail some requests, production only
    if APP_ENV == "production" and random.random() < FAIL_RATE:
        raise HTTPException(status_code=500, detail="Simulated failure")
    return {"message": "Release Guard is running"}


@app.get("/health")
def health():
    # Never fails on purpose, so Kubernetes health checks stay reliable
    return {"status": "ok"}


@app.get("/version")
def version():
    return {"version": APP_VERSION, "environment": APP_ENV}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

# Demo: safe change

# Demo: safe change
