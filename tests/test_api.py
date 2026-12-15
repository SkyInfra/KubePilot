import io
import shutil

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

from kubepilot import api
from kubepilot.recovery import Recovery
from kubepilot.storage import Storage


@pytest.fixture
def http(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "Storage", lambda: Storage(f"sqlite:///{tmp_path / 'test.sqlite3'}"))
    monkeypatch.setattr(api.config, "CONTEXT", "")
    with TestClient(api.app) as client:
        yield client


def test_stream_and_reconnect(http):
    assert http.get("/api/snapshot").json()["connection"] == "disconnected"
    for _ in range(2):
        with http.websocket_connect("/api/events") as socket:
            assert socket.receive_json()["summary"]["cpu"] is None


def test_api_bounds(http):
    assert http.get("/api/impact?target=unknown").status_code == 422
    assert http.get("/api/search?failures=unknown").status_code == 422
    assert len(http.get("/api/search").json()) == 5
    assert (
        http.post("/api/chaos", json={"experiment": "payment-outage", "duration": 91}).status_code
        == 422
    )
    assert http.post("/api/recovery", json={"target": "gateway"}).status_code == 422
    assert (
        http.post(
            "/api/emergency-stop", json={"stopped": True}, headers={"Origin": "https://example.com"}
        ).status_code
        == 403
    )
    assert (
        http.post("/api/vision", content=b"bad", headers={"Content-Type": "image/png"}).status_code
        == 422
    )


@pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract unavailable")
def test_actual_ocr_and_redaction(http):
    image = Image.new("RGB", (960, 160), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=32)
    draw.text((15, 15), "payment CrashLoopBackOff", font=font, fill="black")
    draw.text((15, 76), "password sample-password", font=font, fill="black")
    screenshot = io.BytesIO()
    image.save(screenshot, format="PNG")
    result = http.post(
        "/api/vision", content=screenshot.getvalue(), headers={"Content-Type": "image/png"}
    )
    assert result.status_code == 200, result.text
    payload = result.json()
    assert "CrashLoopBackOff" in payload["detected"]
    assert payload["redactions"] == 1 and "sample-password" not in payload["text"]
    assert payload["boxes"] and payload["processed"] and payload["live_matches"] == []


class FakeLab:
    replicas = 1

    def scale(self, target, expected, desired, dry_run):
        assert self.replicas == expected
        if not dry_run:
            self.replicas = desired

    def ready(self, target, replicas):
        return self.replicas == replicas


def test_real_write_guards_and_cleanup(tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "MODE", "manual")
    lab = FakeLab()
    recovery = Recovery(Storage(f"sqlite:///{tmp_path / 'recovery.sqlite3'}"), lab)
    with pytest.raises(ValueError):
        recovery.inject("payment-outage", False, False, 25)
    assert recovery.inject("payment-outage", False, True, 25)["status"] == "validated"
    assert lab.replicas == 1
    recovery.inject("payment-outage", True, False, 25)
    assert lab.replicas == 0 and recovery.pending()
    recovery.emergency_stop(True)
    with pytest.raises(ValueError):
        recovery.restore("payment", True, False)
    assert import_recovery_stop_and_cleanup(recovery, lab)


def import_recovery_stop_and_cleanup(recovery, lab):
    resumed = Recovery(recovery.storage, lab)
    assert resumed.stopped
    return not resumed.cleanup(True)["pending"] and lab.replicas == 1


def test_fault_worker_only_allows_chaos_and_reestablishes_idle(tmp_path, monkeypatch):
    monkeypatch.setattr(api.config, "MODE", "manual")
    lab = FakeLab()
    lab.replicas = 0
    recovery = Recovery(Storage(f"sqlite:///{tmp_path / 'workers.sqlite3'}"), lab)
    with pytest.raises(ValueError):
        recovery.restore("fault-cpu", True, True)
    recovery.inject("cpu-overload", True, False, 25)
    assert recovery.pending()[0]["target"] == "fault-cpu"
    assert lab.replicas == 1
    assert recovery.cleanup(True)["pending"] == []
    assert lab.replicas == 0
