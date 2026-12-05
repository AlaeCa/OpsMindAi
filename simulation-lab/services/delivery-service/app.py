import json
import logging
import os
import time
import urllib.error
import urllib.request

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

SERVICE_NAME = os.getenv("SERVICE_NAME", "delivery-service")
CHAUFFEUR_SERVICE_URL = os.getenv("CHAUFFEUR_SERVICE_URL", "http://chauffeur-service:8082")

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
FAULT_STATE = {"redis_down": False, "kafka_down": False, "network_partition": False}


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
    if FAULT_STATE["redis_down"]:
        log_json("ERROR", "RedisConnectionException: Unable to connect to redis-lab:6379")
        return {"status": "DEGRADED", "service": SERVICE_NAME, "redis": "DOWN"}
    return {"status": "UP", "service": SERVICE_NAME}


@app.get("/api/deliveries")
def list_deliveries():
    if FAULT_STATE["network_partition"]:
        log_json("ERROR", "Network timeout calling chauffeur-service")
        raise HTTPException(status_code=504, detail="Downstream chauffeur-service timeout")
    if FAULT_STATE["kafka_down"]:
        log_json("ERROR", "KafkaException: Broker not available")
    try:
        with urllib.request.urlopen(f"{CHAUFFEUR_SERVICE_URL}/api/chauffeurs", timeout=2.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return {"deliveries": [{"id": "del-1", "chauffeur": data["chauffeurs"][0]}]}
    except Exception as exc:
        log_json("ERROR", "Downstream chauffeur-service call failed", error=str(exc))
        raise HTTPException(status_code=502, detail=f"Downstream error: {exc}") from exc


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
