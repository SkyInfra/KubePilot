from kubepilot.traffic import RateBaseline, traffic_window


def test_traffic_window_distinguishes_zero_and_missing_rates():
    previous = {"requests": 10, "errors": 2, "duration_ms": 100}
    assert traffic_window(previous, previous, 5)["requests_per_second"] == 0
    assert traffic_window(previous, previous, 5)["error_rate"] is None
    assert traffic_window(previous, previous, 31) is None
    assert traffic_window(previous, {"requests": 0, "errors": 0, "duration_ms": 0}, 5) is None


def test_baseline_detects_burst_without_learning_it_as_normal():
    baseline = RateBaseline()
    for i in (0.4, 0.4, 0.6, 0.4, 0.2, 0.4):
        assert not baseline.observe(i, 2)["traffic_volume_anomaly"]
    burst = baseline.observe(2.4, 12)
    assert burst["traffic_baseline"] == 0.4
    assert burst["traffic_volume_anomaly"]
    assert 2.4 not in baseline.samples
    assert not baseline.observe(0.6, 3)["traffic_volume_anomaly"]
