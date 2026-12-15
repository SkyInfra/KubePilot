"""Exercise each bounded lab failure and record detected evidence."""

import argparse
import json
from pathlib import Path
from time import monotonic
from urllib.error import HTTPError

from .verify_lab import call, wait_for

EXPECTED = {
    "payment-outage": {"payment": "scaled_below_baseline"},
    "redis-outage": {"redis": "scaled_below_baseline"},
    "multiple-outages": {"payment": "scaled_below_baseline", "redis": "scaled_below_baseline"},
    "invalid-configuration": {"fault-config": "CreateContainerConfigError"},
    "cpu-overload": {"fault-cpu": "cpu_overload"},
    "memory-pressure": {"fault-memory": "memory_pressure"},
    "traffic-spike": {"gateway": "traffic_volume_anomaly"},
    "insufficient-capacity": {"fault-capacity": "Unschedulable"},
}


def measure(experiment):
    expected = EXPECTED[experiment]
    payload = {"experiment": experiment, "duration": 80, "approved": True}
    call("chaos", {**payload, "dry_run": True})
    started = monotonic()
    try:
        applied = call("chaos", {**payload, "dry_run": False})
        snapshot = wait_for(
            lambda state: all(
                any(
                    row["target"] == target and fact in row["evidence"]
                    for row in state["incidents"]
                )
                for target, fact in expected.items()
            ),
            timeout=68,
        )
        return {
            "experiment": experiment,
            "seconds_to_detect": round(monotonic() - started, 3),
            "evidence": {
                row["target"]: row["evidence"]
                for row in snapshot["incidents"]
                if row["target"] in expected
            },
            "targets": applied["targets"],
        }
    finally:
        cleanup = call("cleanup", {"stopped": True})
        if cleanup["pending"]:
            raise RuntimeError("Lab cleanup remains pending after the experiment")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("experiments", metavar="EXPERIMENT", nargs="*")
    args = parser.parse_args()
    results = (
        json.loads(args.output.read_text()) if args.experiments and args.output.exists() else []
    )
    failed = []
    for name in args.experiments or EXPECTED:
        try:
            result = measure(name)
        except (TimeoutError, RuntimeError, HTTPError) as error:
            failed.append(name)
            print(f"{name}: {error}", flush=True)
            continue
        results = [previous for previous in results if previous["experiment"] != name]
        results.append(result)
        args.output.write_text(json.dumps(results, indent=2) + "\n")
        print(f"{name}: {result['seconds_to_detect']} s", flush=True)
    if failed:
        raise SystemExit("Unverified experiments: " + ", ".join(failed))
