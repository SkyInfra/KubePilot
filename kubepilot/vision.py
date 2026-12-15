"""Preprocess infrastructure screenshots, classify observations and redact output."""

import base64
import io
import re
import warnings
from time import perf_counter

import cv2
import numpy as np
import pytesseract
from PIL import Image, ImageOps

from .expert import forward
from .prolog import infer

SIGNALS = {
    "CrashLoopBackOff": r"crash\s*loop\s*back\s*off",
    "ImagePullBackOff": r"(?:image\s*pull\s*back\s*off|err\s*image\s*pull)",
    "OOMKilled": r"oom\s*killed",
    "Docker failure": r"docker daemon|failed to solve|no such image",
    "CI/CD failure": r"process completed with exit code [1-9]|pipeline failed|ruff[^\n]*\n[\s\S]*?found [1-9]\d* errors?",
    "Grafana alert": r"grafana|alerting",
    "Application error": r"http\s+[45]\d\d",
    "Prometheus alert": r'(?i)/api/v1/alerts[\s\S]*?"firing"',
    "Cloud warning": r"quota exceeded|accessdenied|permission denied",
}
SENSITIVE = re.compile(
    r"(?i)\b(token|secret|password|passwd|api[-_ ]?key|authorization|bearer|private key)\b|"
    r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\beyJ[A-Za-z0-9_-]{8,}\.|"
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)


def candidates(grey, baseline):
    blurred = cv2.medianBlur(grey, 3)
    _, otsu = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    if np.mean(otsu) < 127:
        otsu = cv2.bitwise_not(otsu)
    yield "Global threshold / block", otsu, 6
    if baseline:
        return
    # A short image often contains small glyphs. A size cap also bounds OCR latency.
    height, width = grey.shape
    scale = min(2.0, 2400 / max(width, height), max(1.0, 1550 / width))
    image = cv2.resize(grey, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    if np.median(image) < 110:
        image = cv2.bitwise_not(image)
    enhanced = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(image)
    filtered = cv2.bilateralFilter(enhanced, 5, 22, 22)
    yield "Contrast and denoise / sparse", filtered, 11
    adaptive = cv2.adaptiveThreshold(
        filtered, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 12
    )
    yield "Adaptive threshold / block", adaptive, 6


def recognize(processed, segmentation):
    result = pytesseract.image_to_data(
        processed, output_type=pytesseract.Output.DICT, config=f"--psm {segmentation}", timeout=5
    )
    lines = {}
    for i, raw in enumerate(result["text"]):
        word = raw.strip()
        score = float(result["conf"][i])
        if word and score >= 0:
            box = {key: int(result[key][i]) for key in ("left", "top", "width", "height")}
            line = tuple(result[key][i] for key in ("page_num", "block_num", "par_num", "line_num"))
            lines.setdefault(line, []).append({**box, "text": word, "confidence": score})
    return lines


def score(lines, max_chars):
    words = [word for line in lines.values() for word in line]
    length = sum(sum(char.isalnum() for char in box["text"]) for box in words)
    if not length:
        return 0
    quality = (
        sum(box["confidence"] * sum(char.isalnum() for char in box["text"]) for box in words)
        / length
    )
    # Favor coverage so a single confidently recognized word cannot beat a full screen.
    return quality * (0.65 + 0.35 * min(1.0, length / max(max_chars, 1)))


def structured(text):
    normalized = text
    for name in ("CrashLoopBackOff", "ImagePullBackOff", "OOMKilled"):
        normalized = re.sub(SIGNALS[name], name, normalized, flags=re.IGNORECASE)

    findings = []
    for line in normalized.splitlines():
        for reason in ("CrashLoopBackOff", "ImagePullBackOff", "OOMKilled"):
            if reason not in line:
                continue
            row = re.search(r"^([a-z0-9][a-z0-9.-]*)\s+(\d+/\d+)\s+" + reason + r"\b", line)
            explicit = re.search(r"\b(?:pod|deployment)[/ ]([a-z0-9][a-z0-9.-]*)\b", line)
            findings.append(
                dict(
                    reason=reason,
                    workload=row[1] if row else explicit[1] if explicit else None,
                    readiness=row[2] if row else None,
                    evidence=line,
                )
            )
    return normalized, findings


def redact(lines, processed):
    text_lines, boxes, redactions = [], [], 0
    for line in lines.values():
        text = " ".join(item["text"] for item in line)
        if SENSITIVE.search(text):
            redactions += 1
            text_lines.append("[Redacted line]")
            x0 = min(item["left"] for item in line)
            y0 = min(item["top"] for item in line)
            x1 = max(item["left"] + item["width"] for item in line)
            y1 = max(item["top"] + item["height"] for item in line)
            processed[max(0, y0 - 4) : y1 + 4, max(0, x0 - 4) : x1 + 4] = 0
        else:
            text_lines.append(text)
            boxes.extend(line)
    return "\n".join(text_lines), boxes, redactions


def analyze(data: bytes, snapshot, *, baseline=False):
    started = perf_counter()
    if not 0 < len(data) <= 5_000_000:
        raise ValueError("Choose an image up to 5 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as opened:
                if opened.width * opened.height > 12_000_000:
                    raise ValueError("Image exceeds 12 megapixels.")
                source = ImageOps.exif_transpose(opened).convert("L")
    except (OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ValueError("Choose a valid PNG, JPG, or WebP screenshot.") from error
    attempts = []
    for method, image, segmentation in candidates(np.array(source), baseline):
        try:
            lines = recognize(image, segmentation)
        except RuntimeError:
            continue
        attempts.append((method, image, lines))
    if not attempts:
        raise RuntimeError("OCR processing timed out.")
    max_chars = max(
        sum(len(word["text"]) for line in lines.values() for word in line)
        for _, _, lines in attempts
    )
    method, processed, lines = max(attempts, key=lambda attempt: score(attempt[2], max_chars))
    text, boxes, redactions = redact(lines, processed)
    normalized, findings = structured(text)
    detected = [name for name, pattern in SIGNALS.items() if re.search(pattern, normalized, re.I)]
    matched = [
        w["name"] for w in snapshot.get("workloads", []) if set(w["reasons"]) & set(detected)
    ]
    _, image = cv2.imencode(".png", processed)
    return dict(
        text=normalized,
        raw_text=text,
        findings=findings,
        preprocessing=method,
        elapsed_ms=round((perf_counter() - started) * 1000, 1),
        boxes=boxes,
        detected=detected,
        redactions=redactions,
        width=processed.shape[1],
        height=processed.shape[0],
        confidence=round(sum(b["confidence"] for b in boxes) / len(boxes), 1) if boxes else None,
        processed=base64.b64encode(image).decode(),
        expert=forward(set(detected)),
        prolog=infer({}, {"screenshot": detected}),
        live_matches=matched,
    )
