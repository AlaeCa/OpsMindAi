import json
import logging
import os
import time
import urllib.request

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

SERVICE_NAME = os.getenv("SERVICE_NAME", "api-gateway")
DELIVERY_SERVICE_URL = os.getenv("DELIVERY_SERVICE_URL", "http://delivery-service:8081")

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
FAULT_STATE = {"routing_error": False, "config_error": False}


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
    if FAULT_STATE["config_error"]:
        log_json("ERROR", "ConfigServerUnavailable: Failed to load gateway routes")
        raise HTTPException(status_code=503, detail="Config server unavailable")
    return {"status": "UP", "service": SERVICE_NAME}


@app.get("/api/orders")
def proxy_orders():
    if FAULT_STATE["routing_error"]:
        log_json("ERROR", "GatewayRoutingException: No route found for /api/deliveries")
        raise HTTPException(status_code=502, detail="Gateway routing misconfiguration")
    try:
        with urllib.request.urlopen(f"{DELIVERY_SERVICE_URL}/api/deliveries", timeout=2.5) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        log_json("ERROR", "Upstream delivery-service failure", error=str(exc))
        raise HTTPException(status_code=502, detail=f"Upstream error: {exc}") from exc


@app.post("/admin/fault")
def set_fault(fault: dict):
    for key in FAULT_STATE:
        if key in fault:
            FAULT_STATE[key] = fault[key]
    if fault.get("reset"):
        for k in FAULT_STATE:
            FAULT_STATE[k] = False
    log_json("WARN", "Fault state updated", fault_state=FAULT_STATE)
    return {"service": SERVICE_NAME, "fault_state": FAULT_STATE}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
