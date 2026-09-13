from __future__ import annotations

from time import perf_counter

from fastapi import Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from atlas.logging import new_request_id, request_id_context

HTTP_REQUESTS = Counter(
    "atlas_http_requests_total",
    "HTTP requests processed by Atlas.",
    ("method", "route", "status"),
)
HTTP_DURATION = Histogram(
    "atlas_http_request_duration_seconds",
    "Time spent processing Atlas HTTP requests.",
    ("method", "route"),
)
MARKET_EVENTS_PROCESSED = Counter(
    "atlas_market_events_processed_total",
    "Market events durably processed by the worker.",
    ("source", "event_type", "result"),
)


class RequestObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = new_request_id(request.headers.get("X-Request-ID"))
        token = request_id_context.set(request_id)
        started_at = perf_counter()
        response: Response | None = None
        try:
            response = await call_next(request)
            return response
        finally:
            route = request.scope.get("route")
            route_path = getattr(route, "path", "unmatched")
            status = response.status_code if response is not None else 500
            HTTP_REQUESTS.labels(request.method, route_path, str(status)).inc()
            HTTP_DURATION.labels(request.method, route_path).observe(perf_counter() - started_at)
            if response is not None:
                response.headers["X-Request-ID"] = request_id
            request_id_context.reset(token)


async def metrics_response() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
