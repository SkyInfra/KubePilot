"""Measure a controlled payment outage with and without KubePilot recovery."""

import argparse
import json
from pathlib import Path
from time import monotonic, sleep
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8000/api/"


def call(route, payload=None, *, timeout=38):
    data = json.dumps(payload).encode() if payload is not None else None
    request = Request(BASE + route, data=data, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


def wait_for(condition, timeout=20):
    start = monotonic()
    while monotonic() - start < timeout:
        snapshot = call("snapshot")
        if condition(snapshot):
            return snapshot
        sleep(0.4)
    raise TimeoutError("Expected lab observation did not arrive")


def observed_ready(snapshot):
    return next((row["ready"] for row in snapshot["workloads"] if row["name"] == "payment"), None)


def run(use_recovery, duration=20):
    experiment = {"experiment": "payment-outage", "duration": duration, "approved": True}
    wait_for(lambda snapshot: observed_ready(snapshot) == 1)
    call("chaos", {**experiment, "dry_run": True})
    started = monotonic()
    try:
        call("chaos", {**experiment, "dry_run": False})
        observed = wait_for(
            lambda snapshot: (
                observed_ready(snapshot) == 0
                and any(item["target"] == "payment" for item in snapshot["incidents"])
            )
        )
        detected = monotonic() - started
        audit = None
        if use_recovery:
            restore = {"target": "payment", "approved": True}
            call("recovery", {**restore, "dry_run": True})
            audit = call("recovery", {**restore, "dry_run": False})
            if not audit["verified"]:
                raise RuntimeError("KubePilot did not verify restored replicas")
        else:
            # Observe the native controller before the experiment's scheduled restoration.
            sleep(8)
            if observed_ready(call("snapshot")) != 0:
                raise RuntimeError("Native readiness unexpectedly returned during observation")
        restored = wait_for(lambda snapshot: observed_ready(snapshot) == 1, duration + 20)
        return {
            "operator_recovery": use_recovery,
            "seconds_to_detect": round(detected, 3),
            "seconds_until_observed_ready": round(monotonic() - started, 3),
            "degraded_ready_replicas": observed["summary"]["ready"],
            "restored_ready_replicas": restored["summary"]["ready"],
            "native_observation_window_seconds": None if use_recovery else 8,
            "restoration": "approved plan" if use_recovery else "scheduled experiment cleanup",
            "recovery_verification": audit,
        }
    finally:
        call("cleanup", {"stopped": True})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--record-db", help="SQLAlchemy SQLite URL for Performance Reports")
    args = cli.parse_args()
    baseline = run(False)
    recovery = run(True, duration=45)
    result = {"native_baseline": baseline, "kubepilot": recovery}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    if args.record_db:
        from kubepilot.storage import Storage

        Storage(args.record_db).add("baseline", result)
    print(args.output)
