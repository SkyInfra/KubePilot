"""Compare observed request rates with a bounded prior-window baseline."""

from collections import deque
from statistics import median


def traffic_window(previous, current, elapsed):
    if (
        elapsed <= 0
        or elapsed > 30
        or any(current[key] < previous[key] for key in ("requests", "errors", "duration_ms"))
    ):
        return None
    requests = current["requests"] - previous["requests"]
    errors = current["errors"] - previous["errors"]
    latency = current["duration_ms"] - previous["duration_ms"]
    return {
        "requests": requests,
        "requests_per_second": round(requests / elapsed, 3),
        "error_rate": round(errors / requests * 100, 1) if requests else None,
        "latency": round(latency / requests, 2) if requests else None,
    }


class RateBaseline:
    """Median and MAD reject bursts without learning them as normal."""

    def __init__(self):
        self.samples = deque(maxlen=24)

    def observe(self, rate, requests):
        count = len(self.samples)
        if count < 6:
            center = threshold = None
            anomaly = requests >= 10
        else:
            center = median(self.samples)
            deviation = median(abs(item - center) for item in self.samples)
            threshold = center + max(0.35, center * 0.5, 4 * deviation)
            anomaly = requests >= 3 and rate > threshold
        if not anomaly:
            self.samples.append(rate)
        return {
            "traffic_baseline": center,
            "traffic_threshold": threshold,
            "traffic_volume_anomaly": anomaly,
            "traffic_baseline_samples": count,
        }
