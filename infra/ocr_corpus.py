"""Collect local command output and score manually reviewed Chromium captures."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import urlopen

from kubepilot.evaluation import measure, summarize

from .lab_config import CONTEXT, kubectl


def output(*args, cwd=None, failure=False):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=15)
    if bool(result.returncode) != failure:
        raise RuntimeError(f"Unexpected exit status from {args[0]}.")
    return (result.stdout + result.stderr).strip()


def collect(directory):
    raw_pods = kubectl(
        "-n",
        CONTEXT,
        "get",
        "pods",
        "-l",
        "app in (payment,cart,redis)",
        "-o",
        "custom-columns=NAME:.metadata.name,STATUS:.status.phase,RESTARTS:.status.containerStatuses[0].restartCount",
    ).strip()
    pod = kubectl(
        "-n",
        CONTEXT,
        "get",
        "pods",
        "-l",
        "app=payment",
        "-o",
        "jsonpath={.items[0].metadata.name}",
    ).strip()
    raw_description = kubectl("-n", CONTEXT, "describe", "pod", pod)
    description = "\n".join(
        line
        for line in raw_description.splitlines()
        if re.match(
            r"^(Name:|Namespace:|Status:|Controlled By:|\s+(Ready:|Restart Count:|cpu:|memory:))",
            line,
        )
    )
    docker = output(
        "docker", "image", "inspect", "kubepilot-ocr-fixture-missing:local", failure=True
    )
    with TemporaryDirectory() as temp:
        Path(temp, "ci_fixture.py").write_text("unused = 1\nimport os\n")
        ruff = str(Path(".venv/bin/ruff").resolve())
        ci = output(
            ruff, "check", "--output-format", "concise", "ci_fixture.py", cwd=temp, failure=True
        )
    try:
        with urlopen("http://127.0.0.1:8080/store/ocr-fixture-missing", timeout=4):
            raise RuntimeError("Expected a real storefront HTTP 404.")
    except HTTPError as error:
        if error.code != 404:
            raise
        app = f"HTTP {error.code}\n{error.read().decode()}"
    with urlopen("http://127.0.0.1:9090/api/v1/alerts", timeout=4) as response:
        alerts = json.load(response)
    count = len(alerts["data"]["alerts"])
    alert_output = json.dumps(
        {
            "status": alerts["status"],
            "data": {
                "alerts": [row["state"] for row in alerts["data"]["alerts"]],
            },
        },
        indent=2,
    )
    sources = [
        ("kubernetes-pods", "kubectl get pods", raw_pods, [], "dark", 17, 860, 195),
        ("pod-description", "kubectl describe pod", description, [], "light", 13, 660, 300),
        ("docker-error", "docker image inspect", docker, ["Docker failure"], "light", 16, 940, 155),
        (
            "prometheus-alerts",
            "/api/v1/alerts",
            alert_output,
            ["Prometheus alert"] if count and "firing" in alert_output else [],
            "dark",
            14,
            560,
            235,
        ),
        (
            "application-404",
            "GET /store/ocr-fixture-missing",
            app,
            ["Application error"],
            "dark",
            18,
            660,
            170,
        ),
        ("ci-lint-failure", "CI job: Ruff", ci, ["CI/CD failure"], "light", 13, 720, 180),
    ]
    directory.mkdir(parents=True, exist_ok=True)
    records = [
        {
            "id": identifier,
            "title": title,
            "transcript": title + "\n" + body,
            "signals": signals,
            "theme": theme,
            "font": font,
            "width": width,
            "height": height,
        }
        for identifier, title, body, signals, theme, font, width, height in sources
    ]
    (directory / "sources.json").write_text(json.dumps(records, indent=2) + "\n")


def review(directory, case):
    sources = json.loads((directory / "sources.json").read_text())
    source = next(item for item in sources if item["id"] == case)
    image = directory / (case + ".png")
    reviewed = {
        "sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
        "reference": source["transcript"],
        "expected_signals": source["signals"],
    }
    path = directory / "reviewed.json"
    references = json.loads(path.read_text()) if path.exists() else {}
    references[case] = reviewed
    path.write_text(json.dumps(references, indent=2) + "\n")


def score(directory):
    sources = json.loads((directory / "sources.json").read_text())
    references = json.loads((directory / "reviewed.json").read_text())
    records = []
    for source in sources:
        name = source["id"]
        approved = references[name]
        data = (directory / (name + ".png")).read_bytes()
        if hashlib.sha256(data).hexdigest() != approved["sha256"]:
            raise ValueError(f"Review the updated screenshot for {name} first.")
        records.append(
            measure(
                data, name, source["theme"], approved["reference"], approved["expected_signals"]
            )
        )
    report = {
        "corpus": "screenshots of real local output",
        "capture": "Chromium terminal-style rendering of verified command output",
        "screenshots": len(records),
        **summarize(records),
        "cases": records,
    }
    (directory / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "cases"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["collect", "review", "score"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("case", nargs="*")
    args = parser.parse_args()
    if args.action == "collect":
        collect(args.directory)
    elif args.action == "review":
        if not args.case:
            parser.error("Name each screenshot whose reference you visually verified.")
        for case in args.case:
            review(args.directory, case)
    else:
        score(args.directory)
