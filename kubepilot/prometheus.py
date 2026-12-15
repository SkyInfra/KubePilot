"""Bounded, read-only Prometheus history queries for the Command Center."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from math import isfinite
from time import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

QUERIES = {
    "cpu": 'sum(kubepilot_pod_cpu_cores{pod!~"fault-.*"}) * 1000',
    "memory": 'sum(kubepilot_pod_memory_bytes{pod!~"fault-.*"}) / 1048576',
    "requests": "sum(rate(kubepilot_gateway_requests_total[1m]))",
    "error_rate": (
        "100 * sum(rate(kubepilot_gateway_errors_total[1m])) / "
        "sum(rate(kubepilot_gateway_requests_total[1m]))"
    ),
    "p95_latency": (
        "1000 * histogram_quantile(0.95, "
        "sum by (le) (rate(kubepilot_gateway_duration_seconds_bucket[1m])))"
    ),
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def query(port, expression, start, end, step):
    args = urlencode({"query": expression, "start": start, "end": end, "step": step})
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        with opener.open(f"http://127.0.0.1:{port}/api/v1/query_range?{args}", timeout=4) as data:
            response = json.loads(data.read(2_000_000))
        if response["status"] != "success" or response["data"]["resultType"] != "matrix":
            return None
        result = response["data"]["result"]
        if not result:
            return {}
        values = {}
        for timestamp, value in result[0]["values"]:
            number = float(value)
            if isfinite(number):
                values[int(timestamp)] = round(number, 3)
        return values
    except (URLError, OSError, ValueError, TypeError, KeyError):
        return None


def history(minutes, port=9090):
    step = 15 if minutes <= 30 else 60
    end = int(time()) // step * step
    start = end - minutes * 60
    with ThreadPoolExecutor(max_workers=len(QUERIES)) as executor:
        tasks = {
            key: executor.submit(query, port, expr, start, end, step)
            for key, expr in QUERIES.items()
        }
        samples = {key: result.result() for key, result in tasks.items()}
    unavailable = [key for key, result in samples.items() if result is None]
    points = [
        {
            "recorded_at": datetime.fromtimestamp(timestamp, UTC).isoformat(),
            **{key: (values or {}).get(timestamp) for key, values in samples.items()},
        }
        for timestamp in range(start, end + 1, step)
    ]
    return {
        "status": "unavailable"
        if len(unavailable) == len(QUERIES)
        else "partial"
        if unavailable
        else "available",
        "source": "Prometheus",
        "unavailable": unavailable,
        "step_seconds": step,
        "points": points,
    }
