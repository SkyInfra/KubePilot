"""Preprocess infrastructure screenshots, classify observations and redact output."""

import base64
import io
import re
import warnings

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
    "Docker failure": r"docker daemon|failed to solve",
    "CI/CD failure": r"process completed with exit code [1-9]|pipeline failed",
    "Grafana alert": r"grafana|alerting",
    "Cloud warning": r"quota exceeded|accessdenied|permission denied",
}
SENSITIVE = re.compile(
    r"(?i)\b(token|secret|password|passwd|api[-_ ]?key|authorization|bearer|private key)\b|"
    r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\beyJ[A-Za-z0-9_-]{8,}\.|"
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)


def analyze(data: bytes, snapshot):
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
    grey = cv2.medianBlur(np.array(source), 3)
    _, processed = cv2.threshold(grey, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    if np.mean(processed) < 127:
        processed = cv2.bitwise_not(processed)
    words = pytesseract.image_to_data(
        processed, output_type=pytesseract.Output.DICT, config="--psm 6", timeout=12
    )
    lines = {}
    for i, raw in enumerate(words["text"]):
        word = raw.strip()
        score = float(words["conf"][i])
        if word and score >= 0:
            box = {key: int(words[key][i]) for key in ("left", "top", "width", "height")}
            line = tuple(words[key][i] for key in ("page_num", "block_num", "par_num", "line_num"))
            lines.setdefault(line, []).append({**box, "text": word, "confidence": score})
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
    text = "\n".join(text_lines)
    detected = [name for name, pattern in SIGNALS.items() if re.search(pattern, text, re.I)]
    matched = [
        w["name"] for w in snapshot.get("workloads", []) if set(w["reasons"]) & set(detected)
    ]
    _, image = cv2.imencode(".png", processed)
    return dict(
        text=text,
        boxes=boxes,
        detected=detected,
        redactions=redactions,
        width=source.width,
        height=source.height,
        confidence=round(sum(b["confidence"] for b in boxes) / len(boxes), 1) if boxes else None,
        processed=base64.b64encode(image).decode(),
        expert=forward(set(detected)),
        prolog=infer({}, {"screenshot": detected}),
        live_matches=matched,
    )
