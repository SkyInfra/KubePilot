"""Write a short-lived, namespace-scoped kubeconfig for the local backend."""

import json
import os
import subprocess
import sys
from pathlib import Path

CONTEXT = "kubepilot-lab"


def kubectl(*args):
    return subprocess.check_output(["kubectl", "--context", CONTEXT, *args], text=True)


def write(path: Path):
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
    document["current-context"] = CONTEXT
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as file:
        json.dump(document, file)


if __name__ == "__main__":
    write(Path(sys.argv[1]))
