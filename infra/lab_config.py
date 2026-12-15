"""Write a short-lived, namespace-scoped kubeconfig for the local backend."""

import argparse
import json
import os
import subprocess
from pathlib import Path

CONTEXT = "kubepilot-lab"


def kubectl(*args):
    return subprocess.check_output(["kubectl", "--context", CONTEXT, *args], text=True)


def write(path: Path, capacity=False):
    source = json.loads(kubectl("config", "view", "--raw", "--flatten", "--minify", "-o", "json"))
    cluster = source["clusters"][0]["cluster"]
    token = kubectl("-n", CONTEXT, "create", "token", "kubepilot", "--duration=8h").strip()
    document = dict(
        apiVersion="v1",
        kind="Config",
        clusters=[{"name": CONTEXT, "cluster": cluster}],
        contexts=[
            {
                "name": CONTEXT,
                "context": {"cluster": CONTEXT, "namespace": CONTEXT, "user": "kubepilot"},
            }
        ],
        users=[{"name": "kubepilot", "user": {"token": token}}],
    )
    if capacity:
        identity = "kubepilot-capacity"
        readonly_token = kubectl(
            "-n", CONTEXT, "create", "token", identity, "--duration=8h"
        ).strip()
        document["users"].append({"name": identity, "user": {"token": readonly_token}})
        document["contexts"].append(
            {
                "name": identity,
                "context": {
                    "cluster": CONTEXT,
                    "namespace": CONTEXT,
                    "user": identity,
                },
            }
        )
    document["current-context"] = CONTEXT
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as file:
        json.dump(document, file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--capacity", action="store_true")
    args = parser.parse_args()
    write(args.path, args.capacity)
