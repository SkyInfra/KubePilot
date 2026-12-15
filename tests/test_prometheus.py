from demo.telemetry import BUCKETS, gateway_exposition, pod_exposition
from kubepilot import prometheus


def test_history_preserves_zero_and_missing(monkeypatch):
    def query(port, expression, start, end, step):
        if expression == prometheus.QUERIES["requests"]:
            return {start: 0.0}
        if expression == prometheus.QUERIES["cpu"]:
            return {start + step: 14.0}
        if expression == prometheus.QUERIES["memory"]:
            return None
        return {}

    monkeypatch.setattr(prometheus, "query", query)
    payload = prometheus.history(15)
    assert payload["status"] == "partial" and payload["unavailable"] == ["memory"]
    first, second = payload["points"][:2]
    assert first["requests"] == 0 and first["cpu"] is None
    assert second["requests"] is None and second["cpu"] == 14.0


def test_exporters_publish_observed_counters_and_quantities():
    exposition = pod_exposition(
        [
            {
                "metadata": {"name": "payment-a"},
                "containers": [{"usage": {"cpu": "100000n", "memory": "20Mi"}}],
            }
        ]
    )
    assert b'kubepilot_pod_cpu_cores{pod="payment-a"} 0.0001' in exposition
    assert b'kubepilot_pod_memory_bytes{pod="payment-a"} 20971520.0' in exposition
    stats = {"requests": 2, "errors": 0, "duration_ms": 15}
    result = gateway_exposition(stats, [0] * len(BUCKETS))
    assert b'kubepilot_gateway_duration_seconds_bucket{le="+Inf"} 2' in result
    assert b"kubepilot_gateway_errors_total 0" in result
