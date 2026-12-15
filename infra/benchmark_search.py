"""Measure equivalent recovery searches with isolated Python peak allocation sampling."""

import argparse
import json
import tracemalloc
from pathlib import Path

from infra.generate import DEPENDENCIES
from kubepilot.search import ALGORITHMS, recovery_search

FAILURES = ["checkout", "gateway", "payment", "redis", "cart", "frontend"]


def benchmark():
    results = []
    for name in ALGORITHMS:
        tracemalloc.start()
        try:
            row = recovery_search(DEPENDENCIES, FAILURES, name)
            _, peak_bytes = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        results.append(
            {key: value for key, value in row.items() if key != "trace"}
            | {"peak_python_bytes": peak_bytes}
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(benchmark(), indent=2) + "\n")
    print(args.output)
