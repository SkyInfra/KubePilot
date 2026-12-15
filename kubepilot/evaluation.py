"""Reference-based OCR evaluation on labeled, synthetic terminal fixtures."""

import argparse
import io
import json
import re
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .vision import analyze

CASES = (
    (
        "terminal-clear",
        "$ kubectl get deployments -n kubepilot-lab\nNAME       READY   UP-TO-DATE\ngateway    1/1     1",
        (),
    ),
    (
        "terminal-faint",
        "$ kubectl get services\nNAME       TYPE        PORT(S)\ngateway    ClusterIP   8080/TCP",
        (),
    ),
    (
        "kubernetes-crash",
        "kubectl get pods\nNAME       READY    STATUS\npayment    0/1      CrashLoopBackOff",
        ("CrashLoopBackOff",),
    ),
    (
        "kubernetes-image",
        "kubectl get pods -n kubepilot-lab\ngateway    0/1      ImagePullBackOff",
        ("ImagePullBackOff",),
    ),
    (
        "kubernetes-memory",
        "kubectl describe pod redis\nLast State: Terminated\nReason: OOMKilled\nExit Code: 137",
        ("OOMKilled",),
    ),
    (
        "docker-daemon",
        "docker compose up\nCannot connect to the Docker daemon.",
        ("Docker failure",),
    ),
    (
        "docker-build",
        "ERROR: failed to solve: executor failed\ncommand returned a non-zero exit code",
        ("Docker failure",),
    ),
    ("ci-step", "Run npm run build\nProcess completed with exit code 1.", ("CI/CD failure",)),
    (
        "ci-pipeline",
        "Pipeline failed at the integration stage\nSee integration logs for details.",
        ("CI/CD failure",),
    ),
    (
        "monitoring",
        "Grafana alert\nPayment error rate is above threshold\nState: Alerting",
        ("Grafana alert",),
    ),
    ("cloud", "Cloud console\nQuota exceeded for requested CPU units.", ("Cloud warning",)),
)

PROFILES = (
    ("clear", 23, "#111624", "#edf1f8", 0),
    ("light", 16, "#f6f7f9", "#29364c", 0),
    ("compact", 12, "#172027", "#9bafb5", 0.35),
)


def render(reference, profile):
    _, size, background, foreground, blur = profile
    image = Image.new("RGB", (790 if size >= 16 else 550, 160), background)
    ImageDraw.Draw(image).multiline_text(
        (15, 13), reference, fill=foreground, font=ImageFont.load_default(size=size), spacing=8
    )
    return image.filter(ImageFilter.GaussianBlur(blur)) if blur else image


def distance(left, right):
    previous = list(range(len(right) + 1))
    for i, item in enumerate(left, 1):
        current = [i]
        for j, other in enumerate(right, 1):
            current.append(min(previous[j] + 1, current[-1] + 1, previous[j - 1] + (item != other)))
        previous = current
    return previous[-1]


def normalize(text):
    return " ".join(re.findall(r"\S+", text))


def summarize(records):
    chars = sum(record["expected_chars"] for record in records)
    words = sum(record["expected_words"] for record in records)
    hits = sum(record["hits"] for record in records)
    predicted = sum(len(record["detected_signals"]) for record in records)
    expected = sum(len(record["expected_signals"]) for record in records)
    return {
        "character_error_rate": sum(record["character_errors"] for record in records) / chars,
        "word_error_rate": sum(record["word_errors"] for record in records) / words,
        "extraction_precision": hits / predicted if predicted else None,
        "extraction_recall": hits / expected if expected else None,
        "extraction_exact_match": sum(record["exact_signals"] for record in records) / len(records),
        "median_processing_ms": round(median(record["elapsed_ms"] for record in records), 1),
    }


def measure(data, name, profile, reference, signals, baseline=False):
    result = analyze(data, {"workloads": []}, baseline=baseline)
    chars, read = normalize(reference), normalize(result["raw_text"])
    expected, detected = set(signals), set(result["detected"])
    return {
        "fixture": name,
        "profile": profile,
        "reference": reference,
        "recognized": result["raw_text"],
        "expected_signals": signals,
        "detected_signals": result["detected"],
        "character_errors": distance(chars, read),
        "word_errors": distance(chars.split(), read.split()),
        "expected_chars": len(chars),
        "expected_words": len(chars.split()),
        "hits": len(detected & expected),
        "exact_signals": detected == expected,
        "elapsed_ms": result["elapsed_ms"],
        "preprocessing": result["preprocessing"],
    }


def evaluate(output):
    output.mkdir(parents=True, exist_ok=True)
    current, baseline = [], []
    for name, reference, signals in CASES:
        for profile in PROFILES:
            data = io.BytesIO()
            render(reference, profile).save(data, format="PNG")
            filename = f"{name}-{profile[0]}.png"
            (output / filename).write_bytes(data.getvalue())
            args = (data.getvalue(), filename, profile[0], reference, signals)
            current.append(measure(*args))
            baseline.append(measure(*args, baseline=True))
    return {
        **summarize(current),
        "fixtures": current,
        "by_profile": {
            profile[0]: summarize([r for r in current if r["profile"] == profile[0]])
            for profile in PROFILES
        },
        "baseline": summarize(baseline),
        "baseline_fixtures": baseline,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--record-db", help="SQLAlchemy SQLite URL for Performance Reports")
    args = parser.parse_args()
    measured = evaluate(args.output)
    (args.output / "ocr-evaluation.json").write_text(json.dumps(measured, indent=2) + "\n")
    summary = {
        key: result
        for key, result in measured.items()
        if key not in {"fixtures", "baseline_fixtures"}
    }
    if args.record_db:
        from .storage import Storage

        Storage(args.record_db).add("evaluation", {**summary, "count": len(measured["fixtures"])})
    print(json.dumps(summary))
