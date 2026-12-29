from fastapi import Request
from prometheus_client import Counter, Histogram

copilot_http_requests_total = Counter(
    "copilot_http_requests_total",
    "Total HTTP requests processed",
    ["method", "path", "status_code"],
)

copilot_http_request_duration_seconds = Histogram(
    "copilot_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
)

copilot_chat_outcomes_total = Counter(
    "copilot_chat_outcomes_total",
    "Chat endpoint outcomes by route and cache status",
    ["endpoint", "route", "cached"],
)

copilot_chat_ttft_seconds = Histogram(
    "copilot_chat_ttft_seconds",
    "Streaming chat time to first token in seconds",
    ["endpoint"],
)


def normalize_metrics_path(request: Request) -> str:
    """Return templated route path (e.g. /api/v1/sessions/{session_id}/messages) to bound cardinality."""
    route = request.scope.get("route")
    route_path = getattr(route, "path", None)
    if route_path:
        return route_path
    return "/__unmatched__"


def record_http_metrics(method: str, path: str, status_code: int, duration_seconds: float) -> None:
    copilot_http_requests_total.labels(
        method=method,
        path=path,
        status_code=str(status_code),
    ).inc()
    copilot_http_request_duration_seconds.labels(
        method=method,
        path=path,
    ).observe(max(0.0, duration_seconds))


def record_chat_outcome(endpoint: str, route: str | None, cached: bool) -> None:
    copilot_chat_outcomes_total.labels(
        endpoint=endpoint,
        route=route or "unknown",
        cached=str(bool(cached)).lower(),
    ).inc()


def record_chat_ttft(endpoint: str, ttft_seconds: float) -> None:
    copilot_chat_ttft_seconds.labels(endpoint=endpoint).observe(max(0.0, ttft_seconds))
