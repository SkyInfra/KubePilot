"""Reference-based OCR evaluation on labeled, synthetic terminal fixtures."""

import argparse
import io
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .vision import analyze

CASES = (
    ("kubernetes-crash", "kubectl get pods\npayment 0/1 CrashLoopBackOff", "CrashLoopBackOff"),
    ("kubernetes-image", "kubectl get pods\ngateway 0/1 ImagePullBackOff", "ImagePullBackOff"),
    ("kubernetes-memory", "kubectl describe pod redis\nLast State: OOMKilled", "OOMKilled"),
)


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


def evaluate(output):
    output.mkdir(parents=True, exist_ok=True)
    records = []
    expected_chars = expected_words = char_errors = word_errors = 0
    hits = predicted = expected = 0
    for name, reference, signal in CASES:
        image = Image.new("RGB", (920, 166), "#0b1424")
        ImageDraw.Draw(image).multiline_text(
            (20, 18), reference, fill="#f8f7f4", font=ImageFont.load_default(size=33), spacing=16
        )
        data = io.BytesIO()
        image.save(data, format="PNG")
        path = output / f"{name}.png"
        path.write_bytes(data.getvalue())
        result = analyze(data.getvalue(), {"workloads": []})
        chars, read = normalize(reference), normalize(result["text"])
        words, discovered = chars.split(), read.split()
        ce = distance(chars, read)
        we = distance(words, discovered)
        expected_chars += len(chars)
        expected_words += len(words)
        char_errors += ce
        word_errors += we
        hits += int(signal in result["detected"])
        predicted += len(result["detected"])
        expected += 1
        records.append(
            {
                "fixture": path.name,
                "reference": reference,
                "recognized": result["text"],
                "expected_signals": [signal],
                "detected_signals": result["detected"],
                "character_errors": ce,
                "word_errors": we,
            }
        )
    return {
        "fixtures": records,
        "character_error_rate": char_errors / expected_chars,
        "word_error_rate": word_errors / expected_words,
        "extraction_precision": hits / predicted if predicted else None,
        "extraction_recall": hits / expected,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--record-db", help="SQLAlchemy SQLite URL for Performance Reports")
    args = parser.parse_args()
    measured = evaluate(args.output)
    (args.output / "ocr-evaluation.json").write_text(json.dumps(measured, indent=2) + "\n")
    summary = {key: result for key, result in measured.items() if key != "fixtures"}
    if args.record_db:
        from .storage import Storage

        Storage(args.record_db).add("evaluation", {**summary, "count": len(measured["fixtures"])})
    print(json.dumps(summary))
