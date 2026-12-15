"""Tiny networked storefront for the dedicated local Kubernetes lab."""

import json
import os
import socket
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError

from telemetry import BUCKETS, gateway_exposition, pod_metrics

ROLE = os.getenv("ROLE", "frontend")
PRODUCTS = [
    {"id": "wire", "name": "Patch Cable", "price_cents": 799},
    {"id": "sensor", "name": "Lab Temperature Sensor", "price_cents": 2499},
]
HTML = b"""<!DOCTYPE html><html lang="en"><meta charset="utf-8">
<title>KubePilot Lab Store</title><main><h1>KubePilot Lab Store</h1>
<button id="catalog">Refresh catalog</button>
<button id="cart">Add patch cable</button><button id="checkout">Checkout</button>
<pre id="result" aria-live="polite"></pre></main>
<script>
async function request(path, method) {
  try {
    const response = await fetch('/store/' + path, {method});
    document.querySelector('#result').textContent = JSON.stringify(await response.json(), null, 2);
  } catch { document.querySelector('#result').textContent = 'Store unavailable'; }
}
document.querySelector('#catalog').onclick = () => request('products', 'GET');
document.querySelector('#cart').onclick = () => request('cart', 'POST');
document.querySelector('#checkout').onclick = () => request('checkout', 'POST');
request('products', 'GET');
</script></html>"""
LOCK = threading.Lock()
STATS = {"requests": 0, "errors": 0, "duration_ms": 0.0}
DURATION_BUCKETS = [0] * len(BUCKETS)
PROCESS_SAMPLE = (time.monotonic(), time.process_time())


def process_metrics():
    global PROCESS_SAMPLE
    with LOCK:
        old_wall, old_cpu = PROCESS_SAMPLE
        wall, cpu = PROCESS_SAMPLE = (time.monotonic(), time.process_time())
    resident_pages = int(Path("/proc/self/statm").read_text().split()[1])
    return {
        "cpu_mcpu": (cpu - old_cpu) * 1000 / max(wall - old_wall, 0.001),
        "memory_mib": resident_pages * os.sysconf("SC_PAGE_SIZE") / 1048576,
    }


def fetch(host, path, method="GET", data=None):
    request = urllib.request.Request(
        f"http://{host}:8080{path}",
        data=json.dumps(data).encode() if data is not None else None,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=2.0) as response:
        return json.load(response)


def redis(*args):
    parts = [str(value).encode() for value in args]
    request = b"*%d\r\n" % len(parts)
    request += b"".join(b"$%d\r\n" % len(part) + part + b"\r\n" for part in parts)
    with socket.create_connection(("redis", 6379), timeout=1.5) as sock:
        sock.sendall(request)
        with sock.makefile("rb") as response:
            line = response.readline(128)
            if line.startswith(b"-") or not line:
                raise ValueError("Redis request failed")
            return line[1:].strip().decode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.serve("GET")

    def do_POST(self):
        self.serve("POST")

    def serve(self, method):
        started = time.monotonic()
        code = 200
        payload = None
        if method == "GET" and (
            (ROLE == "metrics-exporter" and self.path == "/metrics")
            or (ROLE == "gateway" and self.path == "/prometheus")
        ):
            try:
                if ROLE == "metrics-exporter":
                    metrics = pod_metrics()
                else:
                    with LOCK:
                        metrics = gateway_exposition(STATS, DURATION_BUCKETS)
            except (OSError, ValueError, KeyError):
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(metrics)))
            self.end_headers()
            self.wfile.write(metrics)
            return
        try:
            code, payload = self.route(method)
        except HTTPError as error:
            code = error.code
            payload = {
                "error": "A storefront dependency rejected the request."
                if code < 500
                else "A storefront dependency did not respond."
            }
        except (OSError, ValueError):
            code, payload = 503, {"error": "A storefront dependency did not respond."}
        if ROLE == "gateway" and self.path in ("/products", "/cart", "/checkout"):
            with LOCK:
                STATS["requests"] += 1
                STATS["errors"] += int(code >= 500)
                elapsed = time.monotonic() - started
                STATS["duration_ms"] += elapsed * 1000
                for index, threshold in enumerate(BUCKETS):
                    DURATION_BUCKETS[index] += int(elapsed <= threshold)
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header(
            "Content-Type",
            "text/html; charset=utf-8" if isinstance(payload, bytes) else "application/json",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def route(self, method):
        path = self.path
        if ROLE in {"fault-cpu", "fault-memory"} and path == "/metrics" and method == "GET":
            return 200, process_metrics()
        if path == "/healthz":
            if ROLE == "cart":
                redis("PING")
            return 200, {"service": ROLE, "ready": True}
        if ROLE == "frontend":
            if path == "/" and method == "GET":
                return 200, HTML
            if path in ("/store/products", "/store/cart", "/store/checkout"):
                return 200, fetch("gateway", path.removeprefix("/store"), method)
        if ROLE == "gateway":
            if path == "/metrics" and method == "GET":
                with LOCK:
                    return 200, STATS.copy()
            for route, target in (
                ("/products", "product"),
                ("/cart", "cart"),
                ("/checkout", "checkout"),
            ):
                if path == route:
                    return 200, fetch(target, route, method)
        if ROLE == "product" and path == "/products" and method == "GET":
            return 200, PRODUCTS
        if ROLE == "cart" and path == "/cart":
            quantity = (
                redis("INCR", "lab:cart:wire")
                if method == "POST"
                else redis("INCRBY", "lab:cart:wire", 0)
            )
            return 200, {"quantity": int(quantity)}
        if ROLE == "checkout" and path == "/checkout" and method == "POST":
            cart = fetch("cart", "/cart")
            catalog = fetch("product", "/products")
            if not cart["quantity"]:
                return 409, {"error": "Cart is empty."}
            return 200, fetch(
                "payment",
                "/charge",
                "POST",
                {"cents": cart["quantity"] * catalog[0]["price_cents"]},
            )
        if ROLE == "payment" and path == "/charge" and method == "POST":
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 1024:
                return 400, {"error": "Invalid payment request."}
            cents = json.loads(self.rfile.read(length)).get("cents")
            if type(cents) is not int or not 0 < cents <= 100_000_000:
                return 422, {"error": "Invalid simulated amount."}
            return 200, {"accepted": True, "simulated": True, "cents": cents}
        return 404, {"error": "Route unavailable"}


def generate():
    while True:
        try:
            fetch("gateway", "/products")
            fetch("gateway", "/cart")
        except (OSError, ValueError):
            pass
        time.sleep(5)


def run_fault(role):
    """Run one bounded phase and stay idle until the lab scales the worker down."""
    if role == "fault-cpu":
        end = time.monotonic() + 60
        while time.monotonic() < end:
            pass
    elif role == "fault-memory":
        # Touch each page so Kubernetes observes resident memory within the 96 MiB limit.
        pressure = bytearray(74 * 1024 * 1024)
        pressure[::4096] = b"x" * ((len(pressure) + 4095) // 4096)
        time.sleep(60)
        del pressure
    elif role == "fault-traffic":
        for _ in range(60):
            try:
                fetch("gateway", "/products")
            except (OSError, ValueError):
                pass
            time.sleep(0.4)
    threading.Event().wait()


if __name__ == "__main__":
    if ROLE.startswith("fault-"):
        threading.Thread(target=run_fault, args=(ROLE,), daemon=True).start()
    if ROLE == "traffic":
        threading.Thread(target=generate, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
