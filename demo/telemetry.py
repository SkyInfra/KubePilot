"""Prometheus exposition for namespaced Kubernetes Pod Metrics and gateway traffic."""

import json
import os
import re
import ssl
from pathlib import Path
from urllib.request import Request, urlopen

ACCOUNT = Path("/var/run/secrets/kubernetes.io/serviceaccount")
BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5)
SCALE = {
    "n": 1e-9,
    "u": 1e-6,
    "m": 1e-3,
    "k": 1e3,
    "M": 1e6,
    "G": 1e9,
    "Ki": 1024,
    "Mi": 1048576,
    "Gi": 1073741824,
}


def quantity(raw):
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?\d+)?)([A-Za-z]*)", raw)
    if not match:
        raise ValueError("Invalid Kubernetes metric quantity")
    unit = match[2]
    return float(match[1]) * (SCALE[unit] if unit else 1)


def pod_exposition(items):
    lines = ["# TYPE kubepilot_pod_cpu_cores gauge", "# TYPE kubepilot_pod_memory_bytes gauge"]
    for item in items:
        pod = item["metadata"]["name"]
        if not re.fullmatch(r"[a-z0-9.-]+", pod):
            continue
        for resource, metric in (("cpu", "cpu_cores"), ("memory", "memory_bytes")):
            containers = item["containers"]
            usage = [row["usage"][resource] for row in containers if resource in row["usage"]]
            if usage and len(usage) == len(containers):
                lines.append(f'kubepilot_pod_{metric}{{pod="{pod}"}} {sum(map(quantity, usage))}')
    return ("\n".join(lines) + "\n").encode()


def pod_metrics():
    host = os.environ["KUBERNETES_SERVICE_HOST"]
    namespace = (ACCOUNT / "namespace").read_text().strip()
    if namespace != "kubepilot-lab":
        raise ValueError("Unexpected metrics namespace")
    port = os.environ.get("KUBERNETES_SERVICE_PORT_HTTPS", "443")
    url = (
        f"https://{host}:{port}/apis/metrics.k8s.io/v1beta1/namespaces/{namespace}/pods"
        "?labelSelector=kubepilot.io%2Flab%3Dtrue"
    )
    request = Request(
        url, headers={"Authorization": f"Bearer {(ACCOUNT / 'token').read_text().strip()}"}
    )
    context = ssl.create_default_context(cafile=str(ACCOUNT / "ca.crt"))
    with urlopen(request, timeout=3, context=context) as response:
        return pod_exposition(json.load(response)["items"])


def gateway_exposition(stats, counts):
    lines = [
        "# TYPE kubepilot_gateway_requests_total counter",
        f"kubepilot_gateway_requests_total {stats['requests']}",
        "# TYPE kubepilot_gateway_errors_total counter",
        f"kubepilot_gateway_errors_total {stats['errors']}",
        "# TYPE kubepilot_gateway_duration_seconds histogram",
    ]
    lines += [
        f'kubepilot_gateway_duration_seconds_bucket{{le="{threshold:g}"}} {amount}'
        for threshold, amount in zip(BUCKETS, counts, strict=True)
    ]
    lines += [
        f'kubepilot_gateway_duration_seconds_bucket{{le="+Inf"}} {stats["requests"]}',
        f"kubepilot_gateway_duration_seconds_sum {stats['duration_ms'] / 1000}",
        f"kubepilot_gateway_duration_seconds_count {stats['requests']}",
    ]
    return ("\n".join(lines) + "\n").encode()
