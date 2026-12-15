import numpy as np

from kubepilot.vision import candidates, structured


def test_kubernetes_normalization_and_structured_evidence():
    raw = "payment-abc 0/1 Crash Loop Back Off\nReason: OOMKilled"
    normalized, findings = structured(raw)
    assert "CrashLoopBackOff" in normalized and "Crash Loop Back Off" in raw
    assert findings[0] == {
        "reason": "CrashLoopBackOff",
        "workload": "payment-abc",
        "readiness": "0/1",
        "evidence": "payment-abc 0/1 CrashLoopBackOff",
    }
    assert findings[1]["workload"] is None


def test_dark_terminal_candidates_expand_and_use_multiple_segmentations():
    dark = np.full((60, 180), 20, dtype=np.uint8)
    dark[20:24, 20:65] = 235
    original, enhanced, adaptive = list(candidates(dark, False))
    assert original[1].shape == dark.shape
    assert enhanced[1].shape == (120, 360)
    assert enhanced[1].mean() > 200
    assert {original[2], enhanced[2], adaptive[2]} == {6, 11}
