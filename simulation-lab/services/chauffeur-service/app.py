import json
import logging
import os
import time
import urllib.error
import urllib.request

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

SERVICE_NAME = os.getenv("SERVICE_NAME", "chauffeur-service")
LAB_DB_HOST = os.getenv("LAB_DB_HOST", "postgres-lab")
LAB_DB_PORT = int(os.getenv("LAB_DB_PORT", "5432"))

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(SERVICE_NAME)

REQUEST_COUNT = Counter(
    "http_server_requests_seconds_count",
    "HTTP request count",
    ["service", "method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "http_server_requests_seconds",
    "HTTP request latency",
    ["service", "endpoint"],
)

app = FastAPI(title=SERVICE_NAME)
FAULT_STATE = {
    "db_down": False,
    "high_cpu": False,
    "memory_leak": False,
    "pool_exhausted": False,
    "latency_ms": 0,
    "crashed": False,
}
_MEMORY_BALLAST: list[bytearray] = []


def log_json(level: str, message: str, **extra: object) -> None:
    payload = {"ts": time.time(), "level": level, "service": SERVICE_NAME, "msg": message, **extra}
    logger.info(json.dumps(payload))


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        elapsed = time.perf_counter() - start
        path = request.url.path
        if path != "/metrics":
            REQUEST_COUNT.labels(SERVICE_NAME, request.method, path, str(status_code)).inc()
            REQUEST_LATENCY.labels(SERVICE_NAME, path).observe(elapsed)


@app.get("/health")
def health():
    if FAULT_STATE["crashed"]:
        raise HTTPException(status_code=503, detail="Service crashed")
    if FAULT_STATE["db_down"]:
        log_json("ERROR", "Database connection refused", host=LAB_DB_HOST, port=LAB_DB_PORT)
        raise HTTPException(status_code=503, detail="PostgreSQL connection refused")
    if FAULT_STATE["pool_exhausted"]:
        log_json("ERROR", "HikariPool-1 - Connection is not available, request timed out after 30000ms")
        raise HTTPException(status_code=503, detail="Connection pool exhausted")
    return {"status": "UP", "service": SERVICE_NAME}


@app.get("/api/chauffeurs")
def list_chauffeurs():
    if FAULT_STATE["latency_ms"] > 0:
        time.sleep(FAULT_STATE["latency_ms"] / 1000.0)
    if FAULT_STATE["db_down"]:
        log_json("ERROR", "PSQLException: Connection to postgres-lab:5432 refused")
        raise HTTPException(status_code=503, detail="Database unavailable")
    if FAULT_STATE["pool_exhausted"]:
        log_json("ERROR", "Connection pool exhausted")
        raise HTTPException(status_code=503, detail="Connection pool exhausted")
    return {"chauffeurs": [{"id": "ch-1", "status": "available"}]}


@app.post("/admin/fault")
def set_fault(fault: dict):
    for key in FAULT_STATE:
        if key in fault:
            FAULT_STATE[key] = fault[key]
    if fault.get("memory_leak"):
        _MEMORY_BALLAST.append(bytearray(10 * 1024 * 1024))
    if fault.get("reset"):
        for k in FAULT_STATE:
            FAULT_STATE[k] = False if isinstance(FAULT_STATE[k], bool) else 0
        _MEMORY_BALLAST.clear()
    log_json("WARN", "Fault state updated", fault_state=FAULT_STATE)
    return {"service": SERVICE_NAME, "fault_state": FAULT_STATE}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
