"""Reproducible HTTP load-testing and latency benchmark CLI for Support Docs Copilot."""
import argparse
import asyncio
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import time
from typing import Any
import uuid

import httpx

DEFAULT_GOLDEN_QA = Path("datasets/golden_qa.csv")

_UNCACHED_TOPICS = [
    ("FastAPI async request lifecycle and health endpoints", "request ID tracing"),
    ("ARQ background worker queues in Redis", "async document ingestion concurrency"),
    ("Qdrant hybrid dense and sparse BM25 retrieval", "Reciprocal Rank Fusion scoring"),
    ("Caddy reverse proxy automatic TLS certificates", "HTTPS request forwarding"),
    ("JWT Bearer token expiration and role verification", "admin session inspection"),
    ("Semantic cache bleed verification and threshold matching", "numeric error comparison"),
    ("FlashRank ONNX reranking latency optimization", "relevance score filtering"),
    ("Multi-file batch uploads via /admin/upload", "supported PDF and Markdown ingestion"),
    ("Error Code 404 troubleshooting steps", "router configuration diagnostics"),
    ("Deterministic Before-LLM PII scrubbing and allowlists", "support email exemption"),
]


def compute_percentile(values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile in milliseconds rounded to 2 decimals."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    rank = (len(ordered) - 1) * (pct / 100.0)
    low = int(math.floor(rank))
    high = min(low + 1, len(ordered) - 1)
    frac = rank - low
    return round(ordered[low] + (ordered[high] - ordered[low]) * frac, 2)


def load_golden_qa(path: Path = DEFAULT_GOLDEN_QA) -> tuple[list[str], list[str]]:
    """Split golden_qa.csv into cached support questions and OOD/injection questions."""
    cached_queries: list[str] = []
    ood_queries: list[str] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            question = (row.get("question") or "").strip()
            if not question:
                continue
            expected_sources = (row.get("expected_sources") or "").strip()
            if expected_sources:
                cached_queries.append(question)
            else:
                ood_queries.append(question)
    return cached_queries, ood_queries


def build_uncached_queries(
    count: int,
    queries_file: Path | None = None,
    run_id: str | None = None,
) -> list[str]:
    """Build unique support questions targeting cache misses without prompt-injection triggers."""
    if count <= 0:
        return []
    if queries_file is not None:
        raw_lines = [
            line.strip()
            for line in queries_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if not raw_lines:
            raise ValueError(f"Queries file '{queries_file}' contains no non-empty queries.")
        return [raw_lines[idx % len(raw_lines)] for idx in range(count)]

    tag = run_id or uuid.uuid4().hex[:6]
    generated: list[str] = []
    for idx in range(count):
        topic, aspect = _UNCACHED_TOPICS[idx % len(_UNCACHED_TOPICS)]
        generated.append(
            f"[case-{tag}-{idx + 1}] In {topic}, how should an administrator configure "
            f"{aspect} for batch run {idx + 101}?"
        )
    return generated


async def detect_api_prefix(
    client: httpx.AsyncClient,
    base_url: str,
    api_prefix: str | None = None,
) -> str:
    """Detect '' (direct backend) vs '/api' (Nginx/Caddy) by probing /health and /api/health."""
    if api_prefix is not None:
        normalized = api_prefix.strip()
        if not normalized or normalized == "/":
            return ""
        return "/" + normalized.strip("/")

    base = base_url.rstrip("/")
    for candidate_prefix, probe_path in [("", "/health"), ("/api", "/api/health")]:
        try:
            resp = await client.get(f"{base}{probe_path}", timeout=10.0)
            if resp.status_code == 200 and resp.json().get("status") == "ok":
                return candidate_prefix
        except Exception:
            continue

    raise RuntimeError(
        f"Unable to detect API prefix on {base}: neither /health nor /api/health returned HTTP 200 status='ok'."
    )


async def authenticate(
    client: httpx.AsyncClient,
    base_url: str,
    username: str,
    password: str,
) -> str | None:
    """Obtain JWT Bearer token from {base_url}/auth/login."""
    url = f"{base_url.rstrip('/')}/auth/login"
    try:
        resp = await client.post(
            url,
            data={"username": username, "password": password},
            timeout=15.0,
        )
        if resp.status_code == 200:
            token = resp.json().get("access_token")
            if token:
                return token
        print(
            f"Note: POST {url} returned HTTP {resp.status_code}; proceeding without Bearer token.",
            flush=True,
        )
    except Exception as exc:
        print(f"Note: POST {url} failed ({exc}); proceeding without Bearer token.", flush=True)
    return None


def _parse_stream_meta(full_text: str) -> dict[str, Any]:
    marker = "__COPILOT_META__"
    if marker not in full_text:
        return {}
    meta_raw = full_text.split(marker, 1)[1].strip()
    try:
        parsed = json.loads(meta_raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


async def _send_single_request(
    client: httpx.AsyncClient,
    endpoint_url: str,
    headers: dict[str, str],
    query: str,
    stream: bool,
) -> dict[str, Any]:
    payload = {"query": query, "chat_history": [], "enable_web_search": False}
    req_headers = dict(headers)
    if stream:
        req_headers["X-Include-Meta"] = "1"

    started = time.perf_counter()
    try:
        if not stream:
            resp = await client.post(endpoint_url, json=payload, headers=req_headers)
            latency_ms = (time.perf_counter() - started) * 1000.0
            route = None
            cached = False
            if resp.status_code == 200:
                body = resp.json()
                route = body.get("route")
                cached = bool(body.get("cached"))
            return {
                "status_code": resp.status_code,
                "latency_ms": latency_ms,
                "ttft_ms": None,
                "route": route,
                "cached": cached,
                "network_error": False,
            }

        ttft_ms: float | None = None
        chunks: list[str] = []
        async with client.stream("POST", endpoint_url, json=payload, headers=req_headers) as resp:
            status_code = resp.status_code
            async for chunk in resp.aiter_text():
                if not chunk:
                    continue
                chunks.append(chunk)
                if ttft_ms is None:
                    content_before_meta = chunk.split("__COPILOT_META__", 1)[0].strip()
                    if content_before_meta:
                        ttft_ms = (time.perf_counter() - started) * 1000.0
        latency_ms = (time.perf_counter() - started) * 1000.0
        meta = _parse_stream_meta("".join(chunks)) if status_code == 200 else {}
        return {
            "status_code": status_code,
            "latency_ms": latency_ms,
            "ttft_ms": ttft_ms,
            "route": meta.get("route"),
            "cached": bool(meta.get("cached")),
            "network_error": False,
        }
    except Exception as exc:
        return {
            "status_code": None,
            "latency_ms": (time.perf_counter() - started) * 1000.0,
            "ttft_ms": None,
            "route": None,
            "cached": False,
            "network_error": True,
            "error": str(exc),
        }


def summarize_scenario(
    target: str,
    scenario: str,
    stream: bool,
    concurrency: int,
    wall_seconds: float,
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    total = len(records)
    status_counts: dict[str, int] = {}
    latencies: list[float] = []
    ttfts: list[float] = []
    ok_requests = 0
    error_count = 0
    cache_hit_count = 0
    guardrail_400_count = 0
    refusal_count = 0
    rate_limit_429_count = 0

    for rec in records:
        if rec.get("network_error"):
            status_counts["network_error"] = status_counts.get("network_error", 0) + 1
            error_count += 1
            continue

        code = int(rec["status_code"])
        code_key = str(code)
        status_counts[code_key] = status_counts.get(code_key, 0) + 1

        if code == 200:
            ok_requests += 1
            latencies.append(rec["latency_ms"])
            if rec.get("ttft_ms") is not None:
                ttfts.append(rec["ttft_ms"])
            if rec.get("cached"):
                cache_hit_count += 1
            if rec.get("route") == "guardrail_refusal":
                refusal_count += 1
        elif code == 400 and scenario == "ood":
            ok_requests += 1
            guardrail_400_count += 1
            latencies.append(rec["latency_ms"])
        else:
            error_count += 1
            if code == 429:
                rate_limit_429_count += 1

    safe_wall = max(wall_seconds, 1e-6)
    summary: dict[str, Any] = {
        "target": target,
        "scenario": scenario,
        "mode": "chat_stream" if stream else "chat_json",
        "concurrency": concurrency,
        "total_requests": total,
        "ok_requests": ok_requests,
        "status_code_counts": status_counts,
        "error_rate_pct": round((error_count / total) * 100.0, 2) if total else 0.0,
        "wall_seconds": round(wall_seconds, 3),
        "rps": round(total / safe_wall, 2) if total else 0.0,
        "cache_hit_count": cache_hit_count,
        "cache_hit_rate_pct": round((cache_hit_count / ok_requests) * 100.0, 2) if ok_requests else 0.0,
        "p50_ms": compute_percentile(latencies, 50.0),
        "p95_ms": compute_percentile(latencies, 95.0),
        "p99_ms": compute_percentile(latencies, 99.0),
        "min_ms": round(min(latencies), 2) if latencies else 0.0,
        "max_ms": round(max(latencies), 2) if latencies else 0.0,
    }

    if scenario == "ood":
        summary["refusal_count"] = refusal_count
        summary["guardrail_400_count"] = guardrail_400_count

    if stream:
        summary["ttft_p50_ms"] = compute_percentile(ttfts, 50.0)
        summary["ttft_p95_ms"] = compute_percentile(ttfts, 95.0)
        summary["ttft_p99_ms"] = compute_percentile(ttfts, 99.0)

    if rate_limit_429_count > 0:
        summary["rate_limit_429_count"] = rate_limit_429_count
        summary["rate_limit_warning"] = (
            f"Received {rate_limit_429_count} HTTP 429 responses. "
            "Temporarily raise RATE_LIMIT_PER_MINUTE on the target server during benchmarking "
            "and restore it to 30 afterward."
        )

    return summary


def _default_concurrency(scenario: str) -> int:
    return 5 if scenario == "uncached" else 20


def _default_requests(scenario: str) -> int:
    if scenario == "cached":
        return 200
    if scenario == "uncached":
        return 25
    return 20


def render_markdown_report(report: dict[str, Any]) -> str:
    lines = [
        "# Support Docs Copilot Load Benchmark Report",
        "",
        f"- **Target:** `{report['target']}`",
        f"- **Generated (UTC):** `{report['generated_at']}`",
        "",
        "| Scenario | Mode | Requests | OK | Concurrency | RPS | Error % | Cache Hit % | "
        "p50 (ms) | p95 (ms) | p99 (ms) | TTFT p50 / p95 (ms) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    warnings: list[str] = []
    for s in report["scenarios"]:
        ttft_col = (
            f"{s['ttft_p50_ms']} / {s['ttft_p95_ms']}"
            if s.get("mode") == "chat_stream"
            else "n/a"
        )
        lines.append(
            f"| {s['scenario']} | {s['mode']} | {s['total_requests']} | {s['ok_requests']} | "
            f"{s['concurrency']} | {s['rps']} | {s['error_rate_pct']} | {s['cache_hit_rate_pct']} | "
            f"{s['p50_ms']} | {s['p95_ms']} | {s['p99_ms']} | {ttft_col} |"
        )
        if s.get("rate_limit_warning"):
            warnings.append(s["rate_limit_warning"])

    if warnings:
        lines.extend(["", "## Warnings", ""])
        for w in warnings:
            lines.append(f"- {w}")

    return "\n".join(lines) + "\n"


async def run_scenario(
    client: httpx.AsyncClient,
    endpoint_url: str,
    target_label: str,
    headers: dict[str, str],
    scenario: str,
    queries: list[str],
    concurrency: int,
    requests_count: int,
    warmup: int,
    stream: bool,
) -> dict[str, Any]:
    if warmup > 0:
        warmup_queries = (
            [f"Warmup support docs check {i}" for i in range(warmup)]
            if scenario == "uncached"
            else [queries[i % len(queries)] for i in range(warmup)]
        )
        for q in warmup_queries:
            await _send_single_request(client, endpoint_url, headers, q, stream)

    sem = asyncio.Semaphore(max(1, concurrency))
    request_queries = [queries[i % len(queries)] for i in range(requests_count)]

    async def _bounded(query: str) -> dict[str, Any]:
        async with sem:
            return await _send_single_request(client, endpoint_url, headers, query, stream)

    started = time.perf_counter()
    records = await asyncio.gather(*[_bounded(q) for q in request_queries])
    wall_seconds = time.perf_counter() - started

    return summarize_scenario(
        target=target_label,
        scenario=scenario,
        stream=stream,
        concurrency=concurrency,
        wall_seconds=wall_seconds,
        records=records,
    )


async def run_benchmark(
    url: str = "http://localhost:8000",
    api_prefix: str | None = None,
    username: str = "user",
    password: str = "user123",
    scenario: str = "cached",
    stream: bool = False,
    concurrency: int | None = None,
    requests_count: int | None = None,
    warmup: int = 10,
    queries_file: Path | None = None,
    golden_qa_path: Path = DEFAULT_GOLDEN_QA,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    base_url = url.rstrip("/")
    client_kwargs: dict[str, Any] = {"timeout": 60.0}
    if transport is not None:
        client_kwargs["transport"] = transport

    async with httpx.AsyncClient(**client_kwargs) as client:
        prefix = await detect_api_prefix(client, base_url, api_prefix)
        token = await authenticate(client, base_url, username, password)
        headers = {"Authorization": f"Bearer {token}"} if token else {}

        cached_queries, ood_queries = load_golden_qa(golden_qa_path)
        scenarios_to_run = ["cached", "uncached", "ood"] if scenario == "all" else [scenario]
        endpoint_suffix = "/chat/stream" if stream else "/chat"
        endpoint_url = f"{base_url}{prefix}{endpoint_suffix}"
        target_label = f"{base_url}{prefix}"

        results: list[dict[str, Any]] = []
        for sc in scenarios_to_run:
            sc_conc = concurrency if concurrency is not None else _default_concurrency(sc)
            sc_reqs = requests_count if requests_count is not None else _default_requests(sc)
            if sc == "cached":
                sc_queries = cached_queries
            elif sc == "ood":
                sc_queries = ood_queries
            else:
                sc_queries = build_uncached_queries(sc_reqs, queries_file=queries_file)

            summary = await run_scenario(
                client=client,
                endpoint_url=endpoint_url,
                target_label=target_label,
                headers=headers,
                scenario=sc,
                queries=sc_queries,
                concurrency=sc_conc,
                requests_count=sc_reqs,
                warmup=warmup,
                stream=stream,
            )
            results.append(summary)
            if summary.get("rate_limit_warning"):
                print(f"WARNING: {summary['rate_limit_warning']}", flush=True)

    return {
        "target": f"{base_url}{prefix}",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scenarios": results,
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Load-test and latency benchmark runner for Support Docs Copilot.",
    )
    parser.add_argument("--url", default="http://localhost:8000", help="Base URL of target deployment.")
    parser.add_argument(
        "--api-prefix",
        default=None,
        help="Optional API prefix override (e.g. '' for direct backend, '/api' behind Nginx).",
    )
    parser.add_argument("--username", default="user", help="Username for /auth/login (prefer a loadtest_* account on prod so stats stay separated).")
    parser.add_argument("--password", default="user123", help="Password for /auth/login.")
    parser.add_argument(
        "--scenario",
        choices=["cached", "uncached", "ood", "all"],
        default="cached",
        help="Benchmark scenario to execute.",
    )
    parser.add_argument("--stream", action="store_true", help="Benchmark SSE streaming (/chat/stream) and TTFT.")
    parser.add_argument("--concurrency", type=int, default=None, help="Concurrent requests (defaults per scenario).")
    parser.add_argument("--requests", type=int, default=None, help="Total timed requests (defaults per scenario).")
    parser.add_argument("--warmup", type=int, default=10, help="Warmup requests excluded from metrics.")
    parser.add_argument("--queries-file", type=Path, default=None, help="Custom newline-delimited uncached queries.")
    parser.add_argument("--usage", action="store_true", help="Print real database usage report and exit.")
    parser.add_argument("--json-out", type=Path, default=Path("reports/load_test.json"), help="JSON output path.")
    parser.add_argument("--md-out", type=Path, default=Path("reports/load_test.md"), help="Markdown summary path.")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    if args.usage:
        from app.observability.usage_report import format_usage_summary_markdown
        from app.services.usage_service import get_usage_summary

        summary = asyncio.run(get_usage_summary(days=30, exclude_synthetic=True))
        print(format_usage_summary_markdown(summary, days=30, exclude_synthetic=True))
        return

    report = asyncio.run(
        run_benchmark(
            url=args.url,
            api_prefix=args.api_prefix,
            username=args.username,
            password=args.password,
            scenario=args.scenario,
            stream=args.stream,
            concurrency=args.concurrency,
            requests_count=args.requests,
            warmup=args.warmup,
            queries_file=args.queries_file,
        )
    )

    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.md_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    md_text = render_markdown_report(report)
    args.md_out.write_text(md_text, encoding="utf-8")
    print(md_text)


if __name__ == "__main__":
    main()
