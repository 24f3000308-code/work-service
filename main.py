import time
import uuid
import json
import logging
from collections import deque
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

EMAIL = "24f3000308@ds.study.iitm.ac.in" # <-- replace with your email
LOG_BUFFER_MAXLEN = 1000

app = FastAPI()
START_TIME = time.monotonic()
log_buffer: deque = deque(maxlen=LOG_BUFFER_MAXLEN)

REQUEST_COUNTER = Counter(
    "http_requests_total",
    "Total number of HTTP requests received",
    ["path", "method"],
)


def log_event(level: str, path: str, request_id: str, **extra):
    entry = {
        "level": level,
        "ts": datetime.now(timezone.utc).isoformat(),
        "path": path,
        "request_id": request_id,
        **extra,
    }
    log_buffer.append(entry)
    logging.info(json.dumps(entry))
    return entry


logging.basicConfig(level=logging.INFO, format="%(message)s")


@app.middleware("http")
async def instrument_requests(request: Request, call_next):
    request_id = str(uuid.uuid4())
    path = request.url.path
    REQUEST_COUNTER.labels(path=path, method=request.method).inc()
    log_event("info", path, request_id, event="request_received", method=request.method)
    response = await call_next(request)
    log_event("info", path, request_id, event="request_completed", status_code=response.status_code)
    response.headers["X-Request-ID"] = request_id
    return response


@app.get("/work")
async def work(n: int = 1):
    total = 0
    for i in range(max(n, 0)):
        total += sum(j * j for j in range(1000))
    return {"email": EMAIL, "done": n}


@app.get("/metrics")
async def metrics():
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/healthz")
async def healthz():
    uptime_s = max(time.monotonic() - START_TIME, 0.0)
    return {"status": "ok", "uptime_s": uptime_s}


@app.get("/logs/tail")
async def logs_tail(limit: int = 50):
    limit = max(limit, 0)
    entries = list(log_buffer)[-limit:] if limit > 0 else []
    return JSONResponse(content=entries)
