import os
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from prometheus_client import Counter, Gauge, Histogram, make_asgi_app

UPSTREAM_URL = os.getenv(
    "VLLM_UPSTREAM_URL",
    "http://127.0.0.1:8000",
).rstrip("/")

UPSTREAM_API_KEY = os.getenv(
    "VLLM_API_KEY",
    "ai-infra-dev-key",
)

GATEWAY_API_KEY = os.getenv(
    "GATEWAY_API_KEY",
    "gateway-dev-key",
)

REQUESTS_TOTAL = Counter(
    "gateway_requests_total",
    "Total requests received by gateway",
    ["path", "method", "status"],
)

REQUEST_ERRORS_TOTAL = Counter(
    "gateway_request_errors_total",
    "Total gateway request errors",
    ["path", "error_type"],
)

REQUEST_LATENCY = Histogram(
    "gateway_request_latency_seconds",
    "Gateway request latency in seconds",
    ["path"],
)

IN_FLIGHT_REQUESTS = Gauge(
    "gateway_in_flight_requests",
    "Current number of in-flight gateway requests",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.client = httpx.AsyncClient(timeout=httpx.Timeout(120.0))
    yield
    await app.state.client.aclose()


app = FastAPI(
    title="AI Infra Inference Gateway",
    version="0.1.0",
    lifespan=lifespan,
)

app.mount("/metrics", make_asgi_app())


def check_api_key(request: Request) -> None:
    authorization = request.headers.get("Authorization", "")
    expected = f"Bearer {GATEWAY_API_KEY}"

    if authorization != expected:
        raise HTTPException(
            status_code=401,
            detail="invalid gateway api key",
        )


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "upstream": UPSTREAM_URL,
    }


@app.get("/ready")
async def ready(request: Request):
    client: httpx.AsyncClient = request.app.state.client

    try:
        response = await client.get(
            f"{UPSTREAM_URL}/health",
            headers={"Authorization": f"Bearer {UPSTREAM_API_KEY}"},
        )
        if response.status_code != 200:
            raise RuntimeError(f"upstream status={response.status_code}")

        return {"status": "ready"}
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"upstream unavailable: {exc}",
        ) from exc


@app.api_route(
    "/v1/{path:path}",
    methods=["GET", "POST", "OPTIONS"],
)
async def proxy_v1(path: str, request: Request):
    check_api_key(request)

    target_url = f"{UPSTREAM_URL}/v1/{path}"
    body = await request.body()

    headers = {
        "Authorization": f"Bearer {UPSTREAM_API_KEY}",
        "Content-Type": request.headers.get(
            "Content-Type",
            "application/json",
        ),
    }

    start = time.perf_counter()
    IN_FLIGHT_REQUESTS.inc()

    try:
        client: httpx.AsyncClient = request.app.state.client

        if request.method == "GET":
            response = await client.get(
                target_url,
                headers=headers,
            )
        else:
            response = await client.post(
                target_url,
                headers=headers,
                content=body,
            )

        latency = time.perf_counter() - start
        REQUEST_LATENCY.labels(path=f"/v1/{path}").observe(latency)
        REQUESTS_TOTAL.labels(
            path=f"/v1/{path}",
            method=request.method,
            status=str(response.status_code),
        ).inc()

        content_type = response.headers.get(
            "content-type",
            "application/json",
        )

        return JSONResponse(
            content=response.json(),
            status_code=response.status_code,
            media_type=content_type,
        )

    except httpx.TimeoutException as exc:
        REQUEST_ERRORS_TOTAL.labels(
            path=f"/v1/{path}",
            error_type="timeout",
        ).inc()

        raise HTTPException(
            status_code=504,
            detail="upstream timeout",
        ) from exc

    except Exception as exc:
        REQUEST_ERRORS_TOTAL.labels(
            path=f"/v1/{path}",
            error_type="proxy_error",
        ).inc()

        raise HTTPException(
            status_code=502,
            detail=f"upstream request failed: {exc}",
        ) from exc

    finally:
        IN_FLIGHT_REQUESTS.dec()